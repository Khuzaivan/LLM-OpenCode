#!/usr/bin/env python3
"""Evaluasi retrieval T-Nose FastAPI (read-only, hanya stdlib Python).

Jalankan dari root Project LLM:
  python evaluate_rag.py --dataset rag_eval_questions.csv --base-url http://127.0.0.1:5007 --top-k 5

Catatan: expected_topic hanya proxy relevansi level TOPIK, bukan ground-truth chunk.
Precision@K, faithfulness, dan perbandingan baseline membutuhkan anotasi/eksperimen terpisah.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def request_search(base_url: str, query: str, top_k: int, timeout: float) -> tuple[dict, float]:
    url = base_url.rstrip('/') + '/api/rag-search'
    payload = json.dumps({'query': query, 'top_k': top_k}).encode('utf-8')
    request = Request(url, data=payload, method='POST', headers={
        'Content-Type': 'application/json', 'Accept': 'application/json'})
    start = time.perf_counter()
    with urlopen(request, timeout=timeout) as response:
        data = json.load(response)
    elapsed_ms = (time.perf_counter() - start) * 1000
    if not isinstance(data, dict) or not isinstance(data.get('results'), list):
        raise ValueError('Format respons FastAPI tidak memiliki results[]')
    return data, elapsed_ms


def load_questions(path: Path) -> list[dict]:
    with path.open('r', newline='', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        required = {'id', 'question', 'expected_topic', 'expected_sensor'}
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError('Header CSV wajib: ' + ', '.join(sorted(required)))
        rows = list(reader)
    if not rows:
        raise ValueError('Dataset evaluasi kosong')
    return rows


def mean(values):
    return round(statistics.mean(values), 4) if values else None


def percentile(values, percentage):
    if not values:
        return None
    values = sorted(values)
    rank = math.ceil(percentage * len(values)) - 1
    return round(values[max(0, rank)], 2)


SENSOR_RE = re.compile(r"(?<![a-z0-9])mq\s*[-_ ]?\s*(\d{1,3})(?!\d)", re.I)


def sensors_in(text):
    return {f"mq{int(x)}" for x in SENSOR_RE.findall(text or "")}


def result_sensors(result):
    """Use explicit V2 sensor matches, not a boolean that hides which MQ matched."""
    if isinstance(result.get("matched_sensors"), list):
        return set(result["matched_sensors"])
    return sensors_in(str(result.get("document_name", "")) + " " + str(result.get("chunk_content", "")))


def run(args):
    questions = load_questions(Path(args.dataset))
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    outdir = Path(args.output_dir)
    outdir.mkdir(parents=True, exist_ok=True)
    prefix = outdir / f'rag_eval_{stamp}'
    cases, ranked_rows, times = [], [], []
    print(f'Mulai evaluasi {len(questions)} pertanyaan | top_k={args.top_k}')

    for n, item in enumerate(questions, 1):
        qid = (item.get('id') or str(n)).strip()
        question = (item.get('question') or '').strip()
        topic = (item.get('expected_topic') or '').strip()
        sensor = (item.get('expected_sensor') or '').lower().replace('-', '').replace(' ', '').strip()
        error = ''
        result = {}
        latency = None
        results = []
        if not question:
            error = 'Pertanyaan kosong'
        else:
            try:
                result, latency = request_search(args.base_url, question, args.top_k, args.timeout)
                results = result['results'][:args.top_k]
                times.append(latency)
            except (HTTPError, URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError) as exc:
                error = f'{type(exc).__name__}: {exc}'[:350]

        relevant_topic_ranks = [i for i, row in enumerate(results, 1)
                                if topic and str(row.get('topic', '')).casefold() == topic.casefold()]
        queried_sensors = sensors_in(question)
        if sensor:
            queried_sensors.add(sensor)
        found_sensors = set().union(*(result_sensors(row) for row in results)) if results else set()
        sensor_match_ranks = [i for i, row in enumerate(results, 1)
                              if sensor and sensor in result_sensors(row)]
        topic_hit = int(bool(relevant_topic_ranks)) if topic else ''
        topic_mrr = round(1 / relevant_topic_ranks[0], 6) if relevant_topic_ranks else (0 if topic else '')
        topic_proxy_p_at_k = (round(len(relevant_topic_ranks) / args.top_k, 6) if topic else '')
        sensor_hit = int(bool(sensor_match_ranks)) if sensor else ''
        all_sensor_hit = int(queried_sensors <= found_sensors) if queried_sensors else ''
        sensor_coverage = round(len(queried_sensors & found_sensors) / len(queried_sensors), 6) if queried_sensors else ''
        source_title_sensors = set().union(*(sensors_in(str(row.get('document_name', ''))) for row in results)) if results else set()
        sensor_title_coverage = round(len(queried_sensors & source_title_sensors) / len(queried_sensors), 6) if queried_sensors else '' 

        cases.append({
            'id': qid, 'question': question, 'expected_topic': topic,
            'expected_sensor': sensor, 'retrieval_method': result.get('retrieval_method', 'unknown'),
            'returned_count': len(results), 'latency_ms': round(latency, 2) if latency is not None else '',
            'topic_hit_at_k_PROXY': topic_hit, 'topic_reciprocal_rank_PROXY': topic_mrr,
            'topic_precision_at_k_PROXY': topic_proxy_p_at_k,
            'sensor_exact_hit_at_k': sensor_hit,
            'query_sensors': ';'.join(sorted(queried_sensors)),
            'found_sensors': ';'.join(sorted(found_sensors)),
            'all_query_sensors_hit_at_k': all_sensor_hit,
            'sensor_coverage_at_k': sensor_coverage,
            'sensor_title_coverage_at_k': sensor_title_coverage,
            'top1_document': results[0].get('document_name', '') if results else '',
            'top1_topic': results[0].get('topic', '') if results else '',
            'error': error,
        })
        for rank, row in enumerate(results, 1):
            ranked_rows.append({
                'question_id': qid, 'question': question, 'rank': rank,
                'expected_topic': topic, 'expected_sensor': sensor,
                'document_name': row.get('document_name', ''),
                'topic': row.get('topic', ''), 'chunk_index': row.get('chunk_index', ''),
                'cosine_score': row.get('score', ''), 'ranking_score': row.get('ranking_score', ''),
                'keyword_score': row.get('keyword_score', ''),
                'exact_sensor_match': row.get('exact_sensor_match', ''),
                'matched_sensors': ';'.join(sorted(result_sensors(row))),
                'topic_match_PROXY': int(str(row.get('topic', '')).casefold() == topic.casefold()) if topic else '',
                'human_relevance_0_1_2': '', 'review_notes': '',
                'chunk_excerpt': str(row.get('chunk_content', '')).replace('\n', ' ')[:350],
            })
        print(f'[{n:02d}/{len(questions)}] {qid:6} | {"ERROR" if error else "OK"} | '
              f'topic_hit={topic_hit} | sensor_hit={sensor_hit} | '
              f'{round(latency) if latency is not None else "-"} ms')

    def write_csv(path, rows):
        if not rows:
            return
        with open(path, 'w', encoding='utf-8-sig', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    cases_path, refs_path, summary_path = (prefix.with_name(prefix.name + suffix)
                                          for suffix in ['_cases.csv', '_references_review.csv', '_summary.json'])
    write_csv(cases_path, cases)
    write_csv(refs_path, ranked_rows)
    succeeded = [c for c in cases if not c['error']]
    topic_cases = [c for c in succeeded if c['expected_topic']]
    sensor_cases = [c for c in succeeded if c['expected_sensor']]
    multi_sensor_cases = [c for c in succeeded if c['query_sensors']]
    summary = {
        'created_at': datetime.now().isoformat(timespec='seconds'),
        'endpoint': args.base_url.rstrip('/') + '/api/rag-search',
        'top_k': args.top_k, 'questions_total': len(questions),
        'success_count': len(succeeded), 'error_count': len(cases) - len(succeeded),
        'latency_mean_ms': mean(times), 'latency_p95_ms': percentile(times, 0.95),
        'topic_hit_rate_at_k_PROXY': mean([c['topic_hit_at_k_PROXY'] for c in topic_cases]),
        'topic_mrr_PROXY': mean([c['topic_reciprocal_rank_PROXY'] for c in topic_cases]),
        'topic_precision_at_k_PROXY': mean([c['topic_precision_at_k_PROXY'] for c in topic_cases]),
        'sensor_exact_hit_rate_at_k': mean([c['sensor_exact_hit_at_k'] for c in sensor_cases]),
        'all_query_sensors_hit_rate_at_k': mean([c['all_query_sensors_hit_at_k'] for c in multi_sensor_cases]),
        'sensor_coverage_mean_at_k': mean([c['sensor_coverage_at_k'] for c in multi_sensor_cases]),
        'sensor_title_coverage_mean_at_k': mean([c['sensor_title_coverage_at_k'] for c in multi_sensor_cases]),
        'retrieval_methods_seen': sorted({c['retrieval_method'] for c in succeeded}),
        'IMPORTANT_LIMITATION': (
            'Metric bertanda PROXY hanya berdasarkan kecocokan label topik; '
            'bukan Precision@K/Recall@K relevansi chunk sesungguhnya. '
            'Penilai manusia harus mengisi human_relevance_0_1_2 pada references_review.csv '
            'untuk penilaian relevansi. Faithfulness jawaban LLM belum diuji. '
            'Perbandingan semantic-only vs hybrid memerlukan dua run yang terkontrol.'),
    }
    with summary_path.open('w', encoding='utf-8') as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print('\nHASIL:', json.dumps(summary, ensure_ascii=False, indent=2))
    print('\nFile:', cases_path, '\n      ', refs_path, '\n      ', summary_path)
    return 0 if summary['error_count'] == 0 else 1


def main():
    parser = argparse.ArgumentParser(description='Evaluasi FastAPI RAG (tanpa mengubah database).')
    parser.add_argument('--dataset', default='rag_eval_questions.csv')
    parser.add_argument('--base-url', default='http://127.0.0.1:5007')
    parser.add_argument('--top-k', type=int, default=5, choices=range(1, 21), metavar='1..20')
    parser.add_argument('--timeout', type=float, default=90)
    parser.add_argument('--output-dir', default='rag_eval_results')
    return run(parser.parse_args())


if __name__ == '__main__':
    sys.exit(main())
