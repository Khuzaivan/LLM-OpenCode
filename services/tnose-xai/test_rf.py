
# ==========================================
# TEST RANDOM FOREST - LOCAL WINDOWS
# ==========================================

import json
import joblib
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
MODEL_DIR = BASE_DIR / "models"

MODEL_PATH = MODEL_DIR / "random_forest_model.joblib"
METADATA_PATH = MODEL_DIR / "model_metadata.json"

print("=== TEST MODEL RANDOM FOREST ===")

# Membaca metadata
with open(METADATA_PATH, "r", encoding="utf-8") as f:
    metadata = json.load(f)

print("Nama model:", metadata["model_name"])
print("Sensor:", metadata["feature_names"])
print("Kategori:", metadata["classes"])

# Memuat model
model = joblib.load(MODEL_PATH)

print("\n=== MODEL BERHASIL DIMUAT ===")
print("Jumlah fitur:", model.n_features_in_)
print("Kategori model:", model.classes_)

assert list(model.feature_names_in_) == metadata["feature_names"]
assert list(model.classes_) == metadata["classes"]

print("\nSTATUS: BERHASIL")
print("Model siap digunakan pada FastAPI.")
