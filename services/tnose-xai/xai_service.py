from pathlib import Path
import json
import numpy as np
import pandas as pd
import joblib
import shap

BASE_DIR = Path(__file__).resolve().parent
MODEL_DIR = BASE_DIR / "model"


class XAIService:
    def __init__(self):
        metadata_path = MODEL_DIR / "model_metadata.json"
        model_path = MODEL_DIR / "random_forest_model.joblib"
        if not metadata_path.is_file() or not model_path.is_file():
            raise FileNotFoundError(
                "File model belum lengkap. Pastikan random_forest_model.joblib "
                "dan model_metadata.json ada di folder model/."
            )

        self.metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        self.feature_names = self.metadata["feature_names"]
        self.model = joblib.load(model_path)
        self.classes = [str(label) for label in self.model.classes_]

        if list(self.model.feature_names_in_) != self.feature_names:
            raise ValueError("Urutan fitur metadata tidak sesuai dengan model.")
        if self.classes != self.metadata["classes"]:
            raise ValueError("Daftar kelas metadata tidak sesuai dengan model.")

        self.explainer = shap.TreeExplainer(self.model)

    def explain_reading(self, sensor_values: dict) -> dict:
        """Prediksi dan jelaskan SATU pembacaan 10 sensor."""
        if not isinstance(sensor_values, dict):
            raise ValueError("Input harus berupa objek/dictionary nama sensor ke nilai.")

        missing = [name for name in self.feature_names if name not in sensor_values]
        extra = [name for name in sensor_values if name not in self.feature_names]
        if missing or extra:
            raise ValueError(f"Sensor tidak cocok. Kurang: {missing}; tidak dikenal: {extra}")

        values = []
        for sensor in self.feature_names:
            try:
                value = float(sensor_values[sensor])
            except (ValueError, TypeError):
                raise ValueError(f"Nilai sensor {sensor} harus berupa angka.") from None
            if not np.isfinite(value):
                raise ValueError(f"Nilai sensor {sensor} tidak boleh NaN/inf.")
            values.append(value)

        reading = pd.DataFrame([values], columns=self.feature_names)
        probabilities = self.model.predict_proba(reading)[0]
        predicted_index = int(np.argmax(probabilities))
        predicted_class = self.classes[predicted_index]

        explanation = self.explainer(reading)
        contributions = np.asarray(explanation.values)[0, :, predicted_index]
        base_value = float(np.asarray(explanation.base_values)[0, predicted_index])

        sensor_explanations = [
            {
                "sensor": sensor,
                "reading": float(reading.iloc[0][sensor]),
                "shap_value": float(contributions[index]),
                "direction": "mendukung" if contributions[index] > 0 else (
                    "mengurangi" if contributions[index] < 0 else "netral"
                ),
            }
            for index, sensor in enumerate(self.feature_names)
        ]
        sensor_explanations.sort(key=lambda entry: abs(entry["shap_value"]), reverse=True)

        return {
            "prediction_scope": "single_sensor_reading",
            "predicted_category": predicted_class,
            "predicted_probability": float(probabilities[predicted_index]),
            "class_probabilities": {
                label: float(probabilities[index])
                for index, label in enumerate(self.classes)
            },
            "shap_base_value": base_value,
            "sensor_contributions": sensor_explanations,
            "shap_additivity_error": float(
                abs(base_value + float(np.sum(contributions)) - probabilities[predicted_index])
            ),
            "aroma_verification": "not_verified",
            "note": "SHAP menjelaskan prediksi kategori, bukan membuktikan jenis aroma atau senyawa tertentu.",
        }


if __name__ == "__main__":
    service = XAIService()
    print("Model siap digunakan")
    print("Sensor:", ", ".join(service.feature_names))
    print("Kategori:", ", ".join(service.classes))
