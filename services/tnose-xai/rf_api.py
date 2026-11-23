
# ==========================================
# STEP 45 - RANDOM FOREST + SHAP + KB API
# ==========================================

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import shap

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from kb_reader import build_scientific_context


BASE_DIR = Path(__file__).resolve().parent
MODEL_DIR = BASE_DIR / "models"

# Load model
model = joblib.load(
    MODEL_DIR / "random_forest_model.joblib"
)

# Load metadata
with open(
    MODEL_DIR / "model_metadata.json",
    "r",
    encoding="utf-8"
) as f:
    metadata = json.load(f)

SENSOR_COLS = metadata["feature_names"]

# SHAP explainer
explainer = shap.TreeExplainer(model)

app = FastAPI(
    title="T-Nose Random Forest XAI API",
    version="2.0.0"
)


class SensorReading(BaseModel):
    MQ6: float
    MQ4: float
    TGS2620: float
    MQ5: float
    MQ2: float
    TGS2602: float
    MQ7: float
    MQ3: float
    MQ135: float
    MQ138: float


class PredictionRequest(BaseModel):
    sample_id: str
    readings: list[SensorReading] = Field(
        min_length=60,
        max_length=60
    )


@app.get("/")
def home():
    return {
        "status": "online",
        "model": "Random Forest",
        "xai": "SHAP",
        "knowledge_base": "enabled",
        "sensor_count": 10
    }


@app.post("/api/predict")
def predict(request: PredictionRequest):

    try:
        # 1. Data sensor
        X = pd.DataFrame(
            [
                reading.model_dump()
                for reading in request.readings
            ],
            columns=SENSOR_COLS
        )

        # 2. Prediksi
        probabilities = model.predict_proba(X)
        mean_probabilities = probabilities.mean(axis=0)

        predicted_idx = int(np.argmax(mean_probabilities))
        predicted_class = str(model.classes_[predicted_idx])

        predicted_probability = float(
            mean_probabilities[predicted_idx]
        )

        # 3. SHAP untuk seluruh pembacaan
        explanation = explainer(X)

        mean_shap = explanation.values[
            :, :, predicted_idx
        ].mean(axis=0)

        mean_base = float(
            explanation.base_values[
                :, predicted_idx
            ].mean()
        )

        reconstructed = float(
            mean_base + mean_shap.sum()
        )

        additivity_valid = bool(
            np.isclose(
                reconstructed,
                predicted_probability,
                atol=1e-6
            )
        )

        # 4. Susun kontribusi sensor
        sensors = []

        for i, sensor in enumerate(SENSOR_COLS):

            value = float(mean_shap[i])

            sensors.append({
                "sensor": sensor,
                "mean_sensor_value": float(
                    X[sensor].mean()
                ),
                "shap_value": value,
                "direction": (
                    "mendukung" if value > 0
                    else "mengurangi" if value < 0
                    else "netral"
                )
            })

        sensors.sort(
            key=lambda s: abs(s["shap_value"]),
            reverse=True
        )

        # 5. Hubungkan ke Knowledge Base
        scientific_context = build_scientific_context(
            shap_sensors=sensors,
            top_n=3
        )

        # 6. Response
        return {
            "sample_id": request.sample_id,
            "prediction": {
                "predicted_category": predicted_class,
                "aggregated_probability": predicted_probability,
                "class_probabilities": {
                    str(cls): float(prob)
                    for cls, prob in zip(
                        model.classes_,
                        mean_probabilities
                    )
                },
                "number_of_readings": len(X)
            },
            "explainability": {
                "method": "SHAP",
                "explained_class": predicted_class,
                "aggregation": "mean_shap_across_readings",
                "base_value": mean_base,
                "reconstructed_probability": reconstructed,
                "additivity_valid": additivity_valid,
                "sensors": sensors
            },
            "scientific_context": scientific_context
        }

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=str(error)
        )
