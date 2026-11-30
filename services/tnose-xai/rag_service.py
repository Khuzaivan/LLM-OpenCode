"""Read-only hybrid retrieval over the existing MySQL documents embeddings.

Semantic cosine similarity + BM25 lexical matching + exact MQ sensor matching.
Does not modify, re-index, or re-embed stored documents. The embedding
model MUST match the one originally used to index the database.

Response keys ``results[].score`` remain COSINE similarity for backward
compatibility. ``ranking_score`` is a separate hybrid ranking metric, NOT
an estimate of confidence, accuracy, or chemical detection.
"""
from __future__ import annotations

import json
import math
import os
import re
import threading
from collections import Counter
from typing import Any

import mysql.connector
import numpy as np
from sentence_transformers import SentenceTransformer

EMBEDDING_MODEL = os.getenv(
    "RAG_EMBEDDING_MODEL", "paraphrase-multilingual-MiniLM-L12-v2"
)

# 'MQ2', 'MQ-2', 'MQ 2' -> 'mq2'; does NOT equate MQ2 and MQ20.
_SENSOR_PATTERN = re.compile(r"(?<![a-z0-9])mq\s*[-_ ]?\s*(\d{1,3})(?!\d)", re.I)
_TOKEN_PATTERN = re.compile(r"[a-z0-9]+", re.I)
_STOPWORDS = frozenset({
    "apa", "apakah", "bagaimana", "berdasarkan", "dalam", "dan", "dari",
    "dengan", "di", "fungsi", "jelaskan", "jelas", "ke", "pada", "yang",
    "untuk", "oleh", "adalah", "sebutkan", "tentang", "sebuah", "antara",
    "referensi", "knowledge", "base", "sumber", "sistem", "sensor",
    "the", "a", "an", "of", "for", "and", "in", "is", "what", "how",
})


def _normalize_text(value: str) -> str:
    """Normalize MQ identifiers before tokenization, preserving other words."""
    return _SENSOR_PATTERN.sub(lambda match: f" mq{int(match.group(1))} ", value.lower())


def _tokens(value: str) -> list[str]:
    return [
        token for token in _TOKEN_PATTERN.findall(_normalize_text(value))
        if token not in _STOPWORDS and (len(token) > 1 or token.isdigit())
    ]


def _sensors(value: str) -> set[str]:
    return {f"mq{int(match.group(1))}" for match in _SENSOR_PATTERN.finditer(value)}


class RAGService:
    def __init__(self) -> None:
        self._model: SentenceTransformer | None = None
        self._model_lock = threading.Lock()

    def _embedding_model(self) -> SentenceTransformer:
        if self._model is None:
            with self._model_lock:
                if self._model is None:
                    self._model = SentenceTransformer(EMBEDDING_MODEL)
        return self._model

    @staticmethod
    def _connection():
        return mysql.connector.connect(
            host=os.getenv("RAG_DB_HOST", "127.0.0.1"),
            port=int(os.getenv("RAG_DB_PORT", "3306")),
            user=os.getenv("RAG_DB_USER", "root"),
            password=os.getenv("RAG_DB_PASSWORD", ""),
            database=os.getenv("RAG_DB_NAME", "mcp_demo_db"),
            connection_timeout=10,
        )

    def search(
        self, query: str, top_k: int = 5, topics: list[str] | None = None
    ) -> dict[str, Any]:
        """Return hybrid-ranked results; ``topics`` is a strict SQL filter."""
        query = query.strip()
        if not query:
            raise ValueError("Query tidak boleh kosong")
        top_k = max(1, min(20, int(top_k)))

        sql = (
            "SELECT id, document_name, topic, chunk_index, chunk_content, embedding "
            "FROM documents"
        )
        params: tuple[Any, ...] = ()
        if topics:
            placeholders = ", ".join(["%s"] * len(topics))
            sql += f" WHERE topic IN ({placeholders})"
            params = tuple(topics)

        connection = self._connection()
        try:
            cursor = connection.cursor(dictionary=True)
            try:
                cursor.execute(sql, params)
                records = cursor.fetchall()
            finally:
                cursor.close()
        finally:
            connection.close()

        if not records:
            return {
                "query": query,
                "count": 0,
                "searched_chunks": 0,
                "results": [],
                "message": "Tidak ada dokumen pada filter topik tersebut.",
            }

        model = self._embedding_model()
        vector = np.asarray(model.encode(query), dtype=np.float32)
        norm = np.linalg.norm(vector)
        if not np.isfinite(norm) or norm == 0:
            raise ValueError("Embedding query tidak valid")
        vector /= norm

        candidates: list[dict[str, Any]] = []
        bad_embeddings = 0
        for item in records:
            try:
                raw = item["embedding"]
                stored = np.asarray(
                    json.loads(raw) if isinstance(raw, (str, bytes, bytearray)) else raw,
                    dtype=np.float32,
                )
                if stored.ndim != 1 or stored.shape != vector.shape:
                    bad_embeddings += 1
                    continue
                stored_norm = np.linalg.norm(stored)
                if not np.isfinite(stored_norm) or stored_norm == 0:
                    bad_embeddings += 1
                    continue
                cosine = float(np.dot(vector, stored / stored_norm))
                if not np.isfinite(cosine):
                    bad_embeddings += 1
                    continue
            except (ValueError, TypeError, OverflowError, json.JSONDecodeError):
                bad_embeddings += 1
                continue

            content = str(item["chunk_content"] or "")
            title = str(item["document_name"] or "")
            topic = str(item["topic"] or "")
            # Title tokens get more weight than body tokens (especially datasheets).
            body_tokens = _tokens(content)
            title_tokens = _tokens(title + " " + topic)
            term_counts = Counter(body_tokens)
            term_counts.update({t: 2 * n for t, n in Counter(title_tokens).items()})
            candidates.append({
                "item": item,
                "cosine": cosine,
                "tf": term_counts,
                "length": len(body_tokens) + 2 * len(title_tokens),
                "sensors": _sensors(title + " " + topic + " " + content),
            })

        if not candidates:
            return {
                "query": query, "count": 0,
                "searched_chunks": len(records),
                "skipped_invalid_embeddings": bad_embeddings,
                "results": [],
                "message": "Tidak ada embedding valid dalam dokumen yang ditemukan.",
            }

        terms = set(_tokens(query))
        n_docs = len(candidates)
        avg_len = sum(c["length"] for c in candidates) / n_docs or 1.0
        doc_freq = Counter()
        for candidate in candidates:
            doc_freq.update(terms.intersection(candidate["tf"].keys()))

        # BM25; only compute IDF for actual query terms, not the full corpus.
        for candidate in candidates:
            bm25 = 0.0
            for term in terms:
                freq = candidate["tf"].get(term, 0)
                if not freq:
                    continue
                df = doc_freq[term]
                idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
                denominator = freq + 1.5 * (
                    1.0 - 0.75 + 0.75 * candidate["length"] / avg_len
                )
                bm25 += idf * (freq * 2.5) / denominator
            candidate["bm25"] = bm25

        # Reciprocal rank fusion avoids mixing raw cosine and BM25 scales.
        semantic_order = sorted(
            range(n_docs), key=lambda i: (-candidates[i]["cosine"], i)
        )
        keyword_order = sorted(
            range(n_docs), key=lambda i: (-candidates[i]["bm25"], i)
        )
        semantic_rank = {index: rank for rank, index in enumerate(semantic_order, 1)}
        keyword_rank = {index: rank for rank, index in enumerate(keyword_order, 1)}

        targets = _sensors(query)
        for index, candidate in enumerate(candidates):
            candidate["ranking_score"] = (
                0.65 / (60 + semantic_rank[index])
                + 0.35 / (60 + keyword_rank[index])
            )
            # Prefer chunks that explicitly mention the sensor requested.
            # Do not invent a match if none exists in the retrieved corpus.
            candidate["exact_sensor_match"] = bool(targets & candidate["sensors"])

        if targets and any(c["exact_sensor_match"] for c in candidates):
            candidates.sort(key=lambda c: (
                not c["exact_sensor_match"],
                -c["ranking_score"],
                -c["cosine"],
            ))
        else:
            candidates.sort(key=lambda c: (-c["ranking_score"], -c["cosine"]))

        results = []
        for candidate in candidates[:top_k]:
            item = candidate["item"]
            results.append({
                "id": int(item["id"]),
                "document_name": item["document_name"],
                "topic": item["topic"],
                "chunk_index": int(item["chunk_index"]),
                "chunk_content": item["chunk_content"],
                "score": round(candidate["cosine"], 6),
                "ranking_score": round(candidate["ranking_score"], 8),
                "keyword_score": round(candidate["bm25"], 6),
                "exact_sensor_match": candidate["exact_sensor_match"],
            })

        return {
            "query": query,
            "count": len(results),
            "searched_chunks": len(records),
            "skipped_invalid_embeddings": bad_embeddings,
            "embedding_model": EMBEDDING_MODEL,
            "topics": topics or [],
            "retrieval_method": "hybrid_cosine_bm25_rrf_sensor_exact",
            "target_sensors": sorted(targets),
            "results": results,
            "warning": (
                "Skor cosine/ranking hanya mengukur relevansi pencarian, bukan bukti "
                "ilmiah, identifikasi VOC, atau konsentrasi aroma. Periksa isi sumber."
            ),
        }
