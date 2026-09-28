"""Konfigurasi central untuk T-Nose XAI service.

Nilai environment bisa di-override lewat env var agar tidak perlu edit file.
"""

from __future__ import annotations

import os
from pathlib import Path

SERVICE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SERVICE_DIR.parent.parent
STORAGE_DIR = PROJECT_ROOT / "storage" / "app" / "tnose"

DATA_DIR = Path(os.getenv("TNOSE_DATA_DIR", STORAGE_DIR / "data"))
MODEL_DIR = Path(os.getenv("TNOSE_MODEL_DIR", STORAGE_DIR / "models"))

# Plot harus berada di bawah storage/app/public supaya bisa disajikan lewat
# symlink public/storage (konvensi Laravel untuk file statis).
PLOT_DIR = Path(
    os.getenv("TNOSE_PLOT_DIR", PROJECT_ROOT / "storage" / "app" / "public" / "tnose" / "plots")
)

DATASET_CSV = DATA_DIR / "dataset.csv"
SUMMARY_CSV = DATA_DIR / "ringkasan_sensor_teh.csv"
LABELS_CSV = DATA_DIR / "labels.csv"

# Taksonomi roda aroma teh (3 cincin: kategori > subkategori > deskriptor).
# Sumber tunggal untuk leksikon aroma, dipakai wheel.py dan knowledge.py.
WHEEL_TAXONOMY_PATH = Path(
    os.getenv("TNOSE_WHEEL_TAXONOMY", SERVICE_DIR / "wheel_taxonomy.json")
)

REGRESSOR_PATH = MODEL_DIR / "rf_regressor.joblib"
CLASSIFIER_PATH = MODEL_DIR / "rf_classifier.joblib"
KMEANS_PATH = MODEL_DIR / "kmeans.joblib"
METRICS_PATH = MODEL_DIR / "metrics.json"
SCALER_PATH = MODEL_DIR / "scaler.joblib"

# 10 sensor GAS dalam urutan kolom pada dataset T-Nose.
SENSORS: list[str] = [
    "MQ2",
    "MQ3",
    "MQ4",
    "MQ5",
    "MQ6",
    "MQ7",
    "MQ135",
    "MQ138",
    "TGS2602",
    "TGS2620",
]

SAMPLE_ID_COLUMN = "Kode Teh"
LABEL_CLASS_COLUMN = "Class"
LABEL_SCORE_COLUMN = "Score"
LABEL_CATEGORY_COLUMN = "Kategori"

MODE_SUPERVISED = "supervised"
MODE_UNSUPERVISED = "unsupervised"

# "auto" memakai supervised bila labels.csv tersedia, selain itu unsupervised.
MODE = os.getenv("TNOSE_MODE", "auto")

REPEATS_PER_SAMPLE = 60
MIN_ROWS_FOR_SUPERVISED = 3

# Berapa banyak term roda aroma yang dimunculkan pada hasil prediksi.
WHEEL_TOP_TERMS = 5

# Z-score sensor dianggap jenuh (fully intense) pada intensity 1.0.
WHEEL_SATURATION_Z = 2.0

# Term dengan intensitas di bawah ambang ini tidak dilaporkan, agar UI tidak
# menampilkan aroma yang secara praktis tidak berbeda dari baseline.
WHEEL_MIN_INTENSITY = 0.12

PORT = int(os.getenv("TNOSE_XAI_PORT", "5007"))
HOST = os.getenv("TNOSE_XAI_HOST", "127.0.0.1")

RANDOM_STATE = 42
N_ESTIMATORS = 300
LIME_NUM_FEATURES = 8
PLOT_DPI = 110

for _directory in (DATA_DIR, MODEL_DIR, PLOT_DIR):
    _directory.mkdir(parents=True, exist_ok=True)
