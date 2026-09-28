"""FastAPI service T-Nose XAI.

Dipanggil oleh Laravel lewat HTTP (default ``http://127.0.0.1:5007``). Semua
respons sudah berbentuk JSON serializable supaya Blade tinggal merender.

Endpoint:

* ``GET  /health``      - status model + metric ringkas.
* ``GET  /manifest``    - methodology, sensors, claims limits, knowledge base.
* ``GET  /wheel``       - taksonomi roda aroma teh + leksikon untuk prompt LLM.
* ``GET  /samples``     - daftar sampel + ringkasan cluster.
* ``POST /predict``     - prediksi satu observasi (ID sampel atau angka sensor).
* ``POST /explain``     - prediksi + LIME/DALEX/SHAP + term roda aroma + plot.
* ``POST /evaluate``    - uji konsistensi antar metode XAI (fidelity check).
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any, Literal

import numpy as np
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

import config
import dataset
import explainers
import knowledge
import models
import plots
import wheel

app = FastAPI(
    title="T-Nose XAI Service",
    version="1.0.0",
    description="Black-box model + Explainable AI untuk aroma teh hijau berbasis T-Nose.",
)


# --------------------------------------------------------------------------- #
# Cache model
# --------------------------------------------------------------------------- #


@lru_cache(maxsize=1)
def get_bundle() -> models.ModelBundle:
    """Model dimuat sekali lalu di-cache. Retrain = restart service."""
    return models.load()


def _bundle() -> models.ModelBundle:
    try:
        return get_bundle()
    except models.ModelNotReadyError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


# --------------------------------------------------------------------------- #
# Schemas
# --------------------------------------------------------------------------- #


class PredictRequest(BaseModel):
    sample_id: str | None = Field(
        default=None, description="Kode sampel dari dataset, mis. 'GM 655'."
    )
    sensors: dict[str, float] | None = Field(
        default=None, description="Nilai mentah 10 sensor bila tanpa sample_id."
    )

    def resolved_row(self, samples: list[dict]) -> dict:
        if self.sample_id:
            for sample in samples:
                if sample["sample_id"] == self.sample_id:
                    return sample
            raise HTTPException(status_code=404, detail=f"Sampel '{self.sample_id}' tidak ada di dataset.")
        if self.sensors:
            missing = [s for s in config.SENSORS if s not in self.sensors]
            if missing:
                raise HTTPException(status_code=422, detail=f"Sensor wajib belum diisi: {missing}")
            return {"sample_id": "input-manual", **self.sensors}
        raise HTTPException(
            status_code=422, detail="Kirim sample_id atau sensors{} berisi 10 nilai sensor."
        )


class ExplainRequest(PredictRequest):
    methods: list[Literal["lime", "breakdown", "shap", "global_importance"]] | None = None
    top: int = Field(default=8, ge=1, le=20)


class EvaluateRequest(BaseModel):
    top: int = Field(default=5, ge=2, le=10)
    methods: list[str] = Field(default_factory=lambda: ["lime", "breakdown", "shap"])


# --------------------------------------------------------------------------- #
# Health & manifest
# --------------------------------------------------------------------------- #


@app.get("/health")
def health() -> dict[str, Any]:
    try:
        bundle = _bundle()
    except HTTPException as exc:
        return {"status": "not_ready", "detail": exc.detail}

    metrics = bundle.metrics or {}
    return {
        "status": "ok",
        "mode": bundle.mode,
        "target_kind": bundle.target_kind,
        "target_description": bundle.target_description,
        "n_samples": len(bundle.sample_ids),
        "n_features": len(config.SENSORS),
        "sensors": config.SENSORS,
        "trained_at": metrics.get("trained_at"),
        "clusters": len(set(bundle.clusters.values())) if bundle.clusters else 0,
    }


@app.get("/manifest")
def manifest() -> dict[str, Any]:
    bundle = _bundle()
    return {
        "project": "T-Nose Green Tea Aroma XAI",
        "data": dataset.audit(),
        "model": {
            "mode": bundle.mode,
            "target_kind": bundle.target_kind,
            "target_description": bundle.target_description,
            "algorithm": bundle.metrics.get("surrogate", {}).get("algorithm")
            or bundle.metrics.get("regressor", {}).get("algorithm"),
            "metrics": bundle.metrics,
        },
        "xai_methods": [
            {
                "key": "lime",
                "name": "LIME",
                "type": "local",
                "purpose": "Aturan linear lokal, cepat dan mudah dibaca user.",
            },
            {
                "key": "breakdown",
                "name": "DALEX Break Down",
                "type": "local",
                "purpose": "Dekomposisi prediksi dari baseline, menunjukkan urutan kontribusi.",
            },
            {
                "key": "shap",
                "name": "DALEX SHAP",
                "type": "local",
                "purpose": "Shapley value, bebas bias urutan.",
            },
            {
                "key": "global_importance",
                "name": "DALEX Variable Importance",
                "type": "global",
                "purpose": "Permutation importance, persepsi kontribusi sensor secara keseluruhan.",
            },
        ],
        "knowledge": knowledge.knowledge_base(),
        "plotters": list(config.SENSORS),
        "wheel": {
            "categories": len(wheel.taxonomy()["categories"]),
            "descriptors": len(wheel.taxonomy()["descriptors"]),
            "provisional": bool(wheel.taxonomy().get("provisional")),
            "source": wheel.taxonomy().get("source", {}),
        },
    }


@app.get("/wheel")
def wheel_taxonomy() -> dict[str, Any]:
    """Taksonomi roda aroma teh beserta leksikon siap-pakai untuk prompt.

    Dipanggil sekali oleh Laravel (di-cache) lalu dipakai sebagai daftar
    tertutup term yang boleh disebut narator aroma. Menyediakan endpoint ini
    berarti tidak ada lagi daftar aroma yang disalin manual di sisi PHP.
    """
    data = wheel.taxonomy()
    return {
        "rings": data.get("rings", []),
        "categories": data["categories"],
        "subcategories": data["subcategories"],
        "descriptors": data["descriptors"],
        "lexicon": wheel.prompt_lexicon(),
        "claim_limits": wheel.claim_limits(),
        "scoring": data.get("scoring", {}),
        "source": data.get("source", {}),
        "provisional": bool(data.get("provisional")),
        "provisional_reason": data.get("provisional_reason", ""),
        "replacement_instructions": data.get("replacement_instructions", ""),
    }


@app.get("/samples")
def samples() -> dict[str, Any]:
    bundle = _bundle()
    data = dataset.load_dataset()

    items = []
    for index, sample in enumerate(data["samples"]):
        sample_id = sample["sample_id"]
        items.append(
            {
                "sample_id": sample_id,
                "cluster": bundle.clusters.get(sample_id),
                "sensors": {s: round(float(sample[s]), 3) for s in config.SENSORS},
                "z_scores": {
                    s: round(float(bundle.frame.iloc[index][s]), 3) for s in config.SENSORS
                },
                "label_class": sample.get("class") or None,
                "label_score": sample.get("score") or None,
                "label_category": sample.get("category") or None,
            }
        )

    clusters: dict[int, dict[str, Any]] = {}
    for sample_id, cluster in bundle.clusters.items():
        entry = clusters.setdefault(
            cluster, {"cluster": cluster, "members": [], "profile": bundle.cluster_profile.get(str(cluster), {})}
        )
        entry["members"].append(sample_id)

    return {
        "count": len(items),
        "samples": items,
        "clusters": [clusters[k] for k in sorted(clusters)],
        "reference_table": models.sensor_reference_table(bundle.feature_space, data["samples"]),
    }


# --------------------------------------------------------------------------- #
# Predict & explain
# --------------------------------------------------------------------------- #


def _prediction_payload(bundle: models.ModelBundle, row: dict) -> dict[str, Any]:
    frame = bundle.feature_space.to_frame([row])
    z = bundle.feature_space.normalize(frame)

    payload: dict[str, Any] = {
        "sample_id": row.get("sample_id"),
        "mode": bundle.mode,
        "target": bundle.target_description,
        "sensor_description": bundle.feature_space.describe_row(row),
    }

    if bundle.target_kind == "regression":
        value = float(bundle.model.predict(z)[0])
        payload["prediction"] = {
            "value": round(value, 4),
            "scale": "skor aroma (0-100)",
            "band": _score_band(value),
        }
    else:
        proba = np.asarray(bundle.model.predict_proba(z))[0]
        classes = list(bundle.model.classes_)
        payload["prediction"] = {
            "value": round(float(proba[1]) if len(proba) > 1 else float(proba[0]), 4),
            "scale": "probabilitas kelas positif",
            "probabilities": {str(classes[i]): round(float(p), 4) for i, p in enumerate(proba)},
            "predicted_class": str(classes[int(np.argmax(proba))]),
        }

    if bundle.clusters and row.get("sample_id") in bundle.clusters:
        payload["cluster"] = bundle.clusters[row["sample_id"]]
    return payload


def _score_band(value: float) -> str:
    if value >= 80:
        return "Sangat tinggi"
    if value >= 60:
        return "Tinggi"
    if value >= 40:
        return "Sedang"
    return "Rendah"


@app.post("/predict")
def predict(payload: PredictRequest) -> dict[str, Any]:
    bundle = _bundle()
    data = dataset.load_dataset()
    row = payload.resolved_row(data["samples"])
    return _prediction_payload(bundle, row)


@app.post("/explain")
def explain(payload: ExplainRequest) -> dict[str, Any]:
    bundle = _bundle()
    data = dataset.load_dataset()
    row = payload.resolved_row(data["samples"])

    result: dict[str, Any] = {
        "prediction": _prediction_payload(bundle, row),
        "methods": {},
        "errors": {},
        "plots": {},
        "wheel": {},
        "claim_limits": knowledge.knowledge_base()["claim_limits"],
    }

    requested = payload.methods or ["lime", "breakdown", "shap", "global_importance"]
    dispatch = {
        "lime": lambda: explainers.lime_explain(bundle, row, payload.top),
        "breakdown": lambda: explainers.dalex_breakdown(bundle, row, payload.top),
        "shap": lambda: explainers.dalex_shap(bundle, row, payload.top),
        "global_importance": lambda: explainers.global_importance(bundle, payload.top),
    }

    for key in requested:
        if key not in dispatch:
            result["errors"][key] = "Metode tidak dikenal."
            continue
        try:
            result["methods"][key] = dispatch[key]()
        except explainers.ExplanationError as exc:
            result["errors"][key] = str(exc)

    # Term roda aroma dihitung setelah penjelasan XAI tersedia karena intensitas
    # memakai z-score sensor sedangkan bukti pendukungnya memakai kontribusi
    # SHAP/LIME.
    try:
        result["wheel"] = wheel.score(result, top=payload.top)
    except wheel.WheelError as exc:
        result["errors"]["wheel"] = str(exc)

    if row.get("sample_id") in bundle.sample_ids:
        result["plots"]["radar"] = plots.radar(bundle, row["sample_id"])
        # Bar chart ala Colab: inilah gambar yang dikirim ke Gemini sebagai
        # input vision, bukan hanya teks angka.
        result["plots"]["fingerprint"] = plots.fingerprint(bundle, row["sample_id"])
        rollup = result["wheel"].get("category_rollup") or []
        if rollup:
            result["plots"]["wheel"] = plots.wheel_chart(
                bundle, row["sample_id"], rollup
            )

    importance = result["methods"].get("global_importance", {}).get("features")
    if importance:
        result["plots"]["importance"] = plots.importance(
            importance, "Permutation importance (DALEX)", "importance.png"
        )
    breakdown = result["methods"].get("breakdown", {}).get("features")
    if breakdown and row.get("sample_id") in bundle.sample_ids:
        slug = "".join(c if c.isalnum() else "_" for c in row["sample_id"])
        result["plots"]["breakdown"] = plots.importance(
            breakdown, f"Break Down - {row['sample_id']}", f"breakdown_{slug}.png"
        )

    if "top_sensors" not in result:
        result["top_sensors"] = explainers.top_sensors(result, "lime", 5)
    result["top_wheel_terms"] = [t["id"] for t in result["wheel"].get("terms", [])]
    return result

# --------------------------------------------------------------------------- #
# XAI fidelity check
# --------------------------------------------------------------------------- #


@app.post("/evaluate")
def evaluate(payload: EvaluateRequest) -> dict[str, Any]:
    """Uji konsistensi antar metode XAI.

    Jika LIME dan DALEX SHAP memilih sensor yang sama, penjelasanblack-box
    dianggap konsisten. Ini yang dipakai laporan untuk menilai keandalan.
    """
    bundle = _bundle()
    data = dataset.load_dataset()

    per_sample: list[dict[str, Any]] = []
    overlaps: dict[str, list[int]] = {key: [] for key in payload.methods}

    for sample in data["samples"]:
        explanation = explainers.explain_all(bundle, sample)
        if explanation["errors"]:
            per_sample.append(
                {
                    "sample_id": sample["sample_id"],
                    "errors": explanation["errors"],
                    "overlap_count": 0,
                }
            )
            continue

        tops = {
            key: [str(f["sensor"]) for f in explanation["methods"][key]["features"][: payload.top]]
            for key in payload.methods
            if key in explanation["methods"]
        }
        common = set.intersection(*(set(v) for v in tops.values())) if len(tops) > 1 else set()
        for key in overlaps:
            overlaps[key].append(len(common))

        per_sample.append(
            {
                "sample_id": sample["sample_id"],
                "top_sensors": tops,
                "overlap_count": len(common),
                "consistency": round(len(common) / max(payload.top, 1), 3),
            }
        )

    mean_consistency = round(
        sum(item.get("consistency", 0.0) for item in per_sample) / max(len(per_sample), 1), 3
    )
    return {
        "n_samples": len(per_sample),
        "top_n": payload.top,
        "methods_compared": payload.methods,
        "mean_consistency": mean_consistency,
        "verdict": "Konsisten" if mean_consistency >= 0.4 else "Perlu kalibrasi",
        "per_sample": per_sample,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("run:app", host=config.HOST, port=config.PORT, reload=False)
