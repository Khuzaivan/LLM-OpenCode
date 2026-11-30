"""Uji kestabilan kandidat aroma untuk beberapa pembacaan pada kode teh yang sama.

Hanya membaca Excel, memanggil POST /explain, dan menulis hasil CSV/JSON.
Tidak mengubah dataset, model, atau database.
"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
SERVICE = ROOT / 'services' / 'tnose-xai'
sys.path.insert(0, str(SERVICE))
from aroma_hypothesis import infer_aroma  # noqa: E402

SENSORS = ['MQ6', 'MQ4', 'TGS2620', 'MQ5', 'MQ2', 'TGS2602', 'MQ7', 'MQ3', 'MQ135', 'MQ138']


def read_data(path):
    preview = pd.read_excel(path, sheet_name='Main', header=None, nrows=8)
    header = next((i for i, r in preview.iterrows() if 'Kode Teh' in r.values and 'Kategori' in r.values), None)
    if header is None:
        raise ValueError('Tidak menemukan header Kode Teh / Kategori di sheet Main')
    df = pd.read_excel(path, sheet_name='Main', header=header)
    df.columns = df.columns.astype(str).str.strip()
    df = df.dropna(subset=['Kode Teh'] + SENSORS).reset_index(drop=True)
    df['kode_norm'] = df['Kode Teh'].astype(str).str.strip().str.upper()
    return df


def predict(item, endpoint, timeout):
    body = json.dumps({'sensors': {s: float(item[s]) for s in SENSORS}, 'top': 10, 'methods': ['shap']}).encode()
    req = urllib.request.Request(endpoint, data=body, headers={'Content-Type': 'application/json'}, method='POST')
    with urllib.request.urlopen(req, timeout=timeout) as response:
        xai = json.load(response)
    return xai, infer_aroma(xai, taxonomy_path=SERVICE / 'wheel_taxonomy.json')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--excel', default=str(SERVICE / 'data' / 'Dataset e-nose 10 gas sensors (1).xlsx'))
    p.add_argument('--codes', nargs='+', default=['GM 651', 'GM 659', 'GM 646', 'GM 680'])
    p.add_argument('--per-code', type=int, default=5)
    p.add_argument('--endpoint', default='http://127.0.0.1:5007/explain')
    p.add_argument('--output', default='hasil_konsistensi_aroma')
    p.add_argument('--timeout', type=int, default=120)
    a = p.parse_args()
    if a.per_code < 1:
        p.error('--per-code minimal 1')
    df = read_data(Path(a.excel))
    rows = []
    for code in a.codes:
        subset = df[df['kode_norm'] == code.strip().upper()]
        if subset.empty:
            print(f'[WARN] Kode tidak ditemukan: {code}')
            continue
        # Ambil sampel tersebar merata, bukan 5 baris berurutan saja.
        positions = sorted(set(round(i * (len(subset) - 1) / max(1, min(a.per_code, len(subset)) - 1)) for i in range(min(a.per_code, len(subset)))))
        for i, pos in enumerate(positions, 1):
            sample = subset.iloc[pos]
            original_index = int(sample.name)
            try:
                xai, aroma = predict(sample, a.endpoint, a.timeout)
                cats = aroma.get('candidate_categories', [])
                desc = aroma.get('candidate_descriptors_not_identified', [])
                record = {
                    'kode_teh': code.upper(), 'row_main': original_index,
                    'label_kategori': str(sample['Kategori']),
                    'prediksi_rf': xai.get('predicted_category'),
                    'aroma_utama': cats[0]['category'] if cats else '',
                    'skor_heuristik': cats[0]['heuristic_support'] if cats else None,
                    'deskriptor_utama': desc[0]['descriptor'] if desc else '',
                    'sensor_dominan': ', '.join(s['sensor'] for s in aroma.get('dominant_sensors', [])[:3]),
                    'error': '',
                }
                print(f"[{code} {i}/{len(positions)}] RF={record['prediksi_rf']} | {record['aroma_utama']} | {record['deskriptor_utama']}", flush=True)
            except (urllib.error.URLError, TimeoutError, ValueError, KeyError, TypeError, OSError) as err:
                record = {'kode_teh': code.upper(), 'row_main': original_index, 'label_kategori': str(sample['Kategori']), 'prediksi_rf': '', 'aroma_utama': '', 'skor_heuristik': None, 'deskriptor_utama': '', 'sensor_dominan': '', 'error': str(err)}
                print(f'[ERROR] {code} row {original_index}: {err}', flush=True)
            rows.append(record)
    if not rows:
        raise SystemExit('Tidak ada sampel diproses')
    out = Path(a.output)
    pd.DataFrame(rows).to_csv(out.with_suffix('.csv'), index=False, encoding='utf-8-sig')
    summary = []
    for code, group in pd.DataFrame(rows).groupby('kode_teh', sort=False):
        good = group[group.error == '']
        counts = Counter(good['aroma_utama'])
        most = counts.most_common(1)
        summary.append({
            'kode_teh': code, 'berhasil': len(good), 'total': len(group),
            'kategori_aroma_tersering': most[0][0] if most else None,
            'frekuensi_aroma_tersering': most[0][1] if most else 0,
            'konsistensi_kandidat_top1': round(most[0][1] / len(good), 4) if good.size and most else None,
            'distribusi_kategori_aroma': dict(counts),
            'catatan': 'Konsistensi heuristik antar pembacaan, BUKAN akurasi aroma.',
        })
    out.with_suffix('.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print('\n=== RINGKASAN ===')
    for s in summary:
        print(f"{s['kode_teh']}: {s['kategori_aroma_tersering']} ({s['frekuensi_aroma_tersering']}/{s['berhasil']})")
    print(f'File: {out.with_suffix(".csv")} dan {out.with_suffix(".json")}')

if __name__ == '__main__':
    main()
