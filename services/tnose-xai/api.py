"""T-Nose FastAPI: pembacaan tunggal + agregasi data testing per kode sampel."""
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from xai_service import XAIService
from sample_service import SampleService
from rag_service import RAGService

_xai: XAIService | None = None
_samples: SampleService | None = None
_rag = RAGService()


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _xai, _samples
    _xai = XAIService()
    _samples = SampleService(_xai)
    yield
    _samples = None
    _xai = None


app = FastAPI(title='T-Nose XAI API', version='0.3.0', lifespan=lifespan)


class ExplainRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    sample_id: str | None = None
    sensors: dict[str, float] | None = None
    top: int = Field(default=8, ge=1, le=10)
    methods: list[str] | None = None


def get_xai():
    if _xai is None:
        raise HTTPException(503, 'Model belum dimuat')
    return _xai


def get_samples():
    if _samples is None:
        raise HTTPException(503, 'Dataset belum dimuat')
    return _samples


@app.get('/health')
def health() -> dict[str, Any]:
    xai = get_xai()
    return {'status': 'ok', 'model_loaded': True, 'dataset_loaded': _samples is not None,
            'features': xai.feature_names, 'classes': xai.classes,
            'supported_scope': ['single_sensor_reading', 'sample_test_set']}


@app.get('/samples')
def samples():
    records = get_samples().list_samples()
    return {'samples': records, 'count': len(records),
            'data_source': 'Sheet Main (data testing)',
            'warning': 'Kategori aktual hanya tersedia untuk data evaluasi berlabel.'}


@app.post('/explain')
def explain(body: ExplainRequest):
    if body.methods is not None and any(m.lower() != 'shap' for m in body.methods):
        raise HTTPException(422, 'Saat ini hanya metode SHAP yang didukung')
    if (body.sample_id is None) == (body.sensors is None):
        raise HTTPException(422, 'Isi tepat satu: sample_id ATAU sensors.')

    if body.sample_id is not None:
        try:
            result = get_samples().explain_sample(body.sample_id, top=body.top)
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc
        prediction = result['prediction']
        features = [
            {'sensor': s['sensor'], 'reading': s['mean_sensor_value'],
             'contribution': s['shap_value'], 'direction': s['direction']}
            for s in result['explainability']['sensors']
        ]
        # Tambahan alias agar lebih mudah diintegrasikan ke client Laravel.
        return {
            **result,
            'prediction_summary': {'category': prediction['predicted_category'],
                                   'confidence': prediction['aggregated_probability']},
            'methods': {'shap': {'features': features}},
        }

    try:
        result = get_xai().explain_reading(body.sensors)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    features = [
        {'sensor': s['sensor'], 'reading': s['reading'],
         'contribution': s['shap_value'], 'direction': s['direction']}
        for s in result['sensor_contributions'][:body.top]
    ]
    return {
        **result,
        'sample_id': None,
        'prediction': {'prediction': {'category': result['predicted_category'],
                                      'confidence': result['predicted_probability']},
                       'cluster': None},
        'methods': {'shap': {'features': features}},
        'warning': 'Hanya interpretasi prediksi kategori, bukan identifikasi aroma.',
    }


@app.post('/evaluate')
def evaluate():
    raise HTTPException(501, 'Evaluasi endpoint belum diimplementasikan')


@app.get('/wheel')
def wheel():
    raise HTTPException(501, 'Leksikon aroma belum divalidasi')


class RAGSearchRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    query: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)
    topics: list[str] | None = Field(default=None, max_length=10)


@app.post('/api/rag-search')
def rag_search(body: RAGSearchRequest):
    """Read-only search of indexed PDF/Tea Aroma Wheel knowledge."""
    import mysql.connector

    query = body.query.strip()
    if not query:
        raise HTTPException(422, 'Query tidak boleh kosong')
    topics = [topic.strip() for topic in (body.topics or []) if topic.strip()]
    try:
        return _rag.search(query=query, top_k=body.top_k, topics=topics)
    except mysql.connector.Error as exc:
        # Hide DB credentials and connection details from API consumers.
        raise HTTPException(503, 'Koneksi database RAG gagal') from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

# BEGIN AROMA PROFILE INTEGRATION V1
from aroma_profile_api import router as aroma_profile_router

app.include_router(aroma_profile_router)
# END AROMA PROFILE INTEGRATION V1