
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from pathlib import Path
import json
import numpy as np
import mysql.connector

from sentence_transformers import SentenceTransformer

app = FastAPI(
    title="T-NOSE XAI API",
    description="API untuk RAG dan Explainable AI",
    version="1.0.0"
)

# ==========================================
# 1. KONFIGURASI
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

XAI_JSON_PATH = BASE_DIR / "hasil_xai_semua_sampel.json"

db_config = {
    "host": "localhost",
    "user": "root",
    "password": "",
    "database": "mcp_demo_db",
    "port": 3306
}

sensor_columns = [
    "MQ6", "MQ4", "TGS2620", "MQ5", "MQ2",
    "TGS2602", "MQ7", "MQ3", "MQ135", "MQ138"
]

# ==========================================
# 2. LOAD MODEL RAG
# ==========================================

print("Loading model embedding ke RAM...")

model = SentenceTransformer(
    "paraphrase-multilingual-MiniLM-L12-v2"
)

print("Model embedding berhasil dimuat!")

# ==========================================
# 3. LOAD HASIL XAI
# ==========================================

if not XAI_JSON_PATH.exists():
    raise FileNotFoundError(
        f"File XAI tidak ditemukan: {XAI_JSON_PATH}"
    )

with open(XAI_JSON_PATH, "r", encoding="utf-8") as file:
    xai_records = json.load(file)

print(f"Berhasil memuat {len(xai_records)} hasil XAI")

# ==========================================
# 4. REQUEST MODEL
# ==========================================

class QueryRequest(BaseModel):
    prompt: str


class XAIRequest(BaseModel):
    kode_teh: str


# ==========================================
# 5. FUNGSI COSINE SIMILARITY
# ==========================================

def cosine_similarity(v1, v2):
    denominator = (
        np.linalg.norm(v1) * np.linalg.norm(v2)
    )

    if denominator == 0:
        return 0.0

    return np.dot(v1, v2) / denominator


# ==========================================
# 6. ENDPOINT RAG LAMA
# ==========================================

@app.post("/api/rag-search")
def rag_search(request: QueryRequest):

    conn = None
    cursor = None

    try:
        query_vector = model.encode(
            request.prompt
        ).tolist()

        conn = mysql.connector.connect(**db_config)

        cursor = conn.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                document_name,
                topic,
                chunk_content,
                embedding
            FROM documents
        """)

        rows = cursor.fetchall()

        results = []

        for row in rows:
            db_vector = json.loads(row["embedding"])

            score = cosine_similarity(
                query_vector,
                db_vector
            )

            results.append({
                "document_name": row["document_name"],
                "topic": row["topic"],
                "chunk_content": row["chunk_content"],
                "score": float(score)
            })

        results.sort(
            key=lambda x: x["score"],
            reverse=True
        )

        top_context = results[:3]

        return {
            "status": "success",
            "context": top_context
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )

    finally:
        if cursor:
            cursor.close()

        if conn and conn.is_connected():
            conn.close()


# ==========================================
# 7. ENDPOINT XAI
# ==========================================

@app.post("/api/xai-explain")
def xai_explain(request: XAIRequest):

    kode_teh = request.kode_teh.strip()

    if not kode_teh:
        raise HTTPException(
            status_code=400,
            detail="Kode teh tidak boleh kosong"
        )

    # Cari seluruh pengukuran dengan kode teh tersebut
    matched_records = [
        record
        for record in xai_records
        if str(record.get("Kode Teh", "")).strip().lower()
        == kode_teh.lower()
    ]

    if not matched_records:
        raise HTTPException(
            status_code=404,
            detail=f"Hasil XAI untuk {kode_teh} tidak ditemukan"
        )

    results = []

    for index, record in enumerate(matched_records):

        contributions = []

        for sensor in sensor_columns:

            sensor_value = record.get(
                f"Nilai_{sensor}"
            )

            shap_value = record.get(
                f"SHAP_{sensor}"
            )

            contributions.append({
                "sensor": sensor,
                "nilai_sensor": float(sensor_value),
                "shap_value": float(shap_value)
            })

        probabilities = {}

        for category in ["A", "C", "D", "E", "F"]:
            key = f"Probabilitas_{category}"

            if key in record:
                probabilities[category] = float(
                    record[key]
                )

        results.append({
            "pengukuran": index + 1,
            "kategori_aktual": str(
                record["Kategori"]
            ),
            "prediksi": str(
                record["Prediksi"]
            ),
            "probabilitas": probabilities,
            "sensor_contributions": contributions
        })

    return {
        "status": "success",
        "kode_teh": kode_teh,
        "total_pengukuran": len(results),
        "data": results
    }


# ==========================================
# 8. ENDPOINT DAFTAR KODE TEH
# ==========================================

@app.get("/api/xai-codes")
def xai_codes():

    codes = sorted({
        str(record.get("Kode Teh", "")).strip()
        for record in xai_records
        if record.get("Kode Teh")
    })

    return {
        "status": "success",
        "total_kode_teh": len(codes),
        "kode_teh": codes
    }
