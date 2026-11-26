"""Read-only semantic retrieval over existing MySQL documents embeddings.

This module does not modify, re-index, or re-embed stored documents.
The embedding model MUST match the one used by the indexer.
"""
from __future__ import annotations

import json
import os
import threading
from typing import Any

import mysql.connector
import numpy as np
from sentence_transformers import SentenceTransformer


EMBEDDING_MODEL = os.getenv(
    "RAG_EMBEDDING_MODEL", "paraphrase-multilingual-MiniLM-L12-v2"
)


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
        """Return ranked references; optional topics restrict candidates strictly."""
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
                "query": query, "count": 0, "searched_chunks": 0,
                "results": [], "message": "Tidak ada dokumen pada filter topik tersebut.",
            }

        model = self._embedding_model()
        vector = np.asarray(model.encode(query), dtype=np.float32)
        norm = np.linalg.norm(vector)
        if not np.isfinite(norm) or norm == 0:
            raise ValueError("Embedding query tidak valid")
        vector /= norm

        ranked: list[tuple[float, dict[str, Any]]] = []
        bad_embeddings = 0
        for item in records:
            try:
                stored = np.asarray(json.loads(item["embedding"]), dtype=np.float32)
                if stored.ndim != 1 or stored.shape != vector.shape:
                    bad_embeddings += 1
                    continue
                stored_norm = np.linalg.norm(stored)
                if not np.isfinite(stored_norm) or stored_norm == 0:
                    bad_embeddings += 1
                    continue
                score = float(np.dot(vector, stored / stored_norm))
                if not np.isfinite(score):
                    bad_embeddings += 1
                    continue
            except (ValueError, TypeError, json.JSONDecodeError):
                bad_embeddings += 1
                continue
            ranked.append((score, item))

        ranked.sort(key=lambda x: x[0], reverse=True)
        results = [
            {
                "id": int(item["id"]),
                "document_name": item["document_name"],
                "topic": item["topic"],
                "chunk_index": int(item["chunk_index"]),
                "chunk_content": item["chunk_content"],
                "score": round(score, 6),
            }
            for score, item in ranked[:top_k]
        ]
        return {
            "query": query,
            "count": len(results),
            "searched_chunks": len(records),
            "skipped_invalid_embeddings": bad_embeddings,
            "embedding_model": EMBEDDING_MODEL,
            "topics": topics or [],
            "results": results,
            "warning": (
                "Kemiripan semantik bukan bukti ilmiah atau bukti profil aroma sampel. "
                "Periksa sumber sebelum menyimpulkan hubungan sensor, VOC, dan aroma."
            ),
        }
