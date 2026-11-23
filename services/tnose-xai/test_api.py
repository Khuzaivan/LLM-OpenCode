
# ==========================================
# STEP 46 - TEST FASTAPI + RF + SHAP + KB
# T-Nose Project
# ==========================================

import json
from pathlib import Path

import numpy as np
import pandas as pd
import requests


# ==========================================
# 1. KONFIGURASI
# ==========================================

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent.parent

EXCEL_PATH = (
    PROJECT_DIR / "Dataset e-nose 10 gas sensors (1).xlsx"
)

API_URL = "http://127.0.0.1:8001/api/predict"

SAMPLE_ID = "GM 646"

SENSOR_COLS = [
    "MQ6",
    "MQ4",
    "TGS2620",
    "MQ5",
    "MQ2",
    "TGS2602",
    "MQ7",
    "MQ3",
    "MQ135",
    "MQ138"
]

# Hasil referensi dari pengujian Colab sebelumnya
EXPECTED_CATEGORY = "E"
EXPECTED_PROBABILITY = 0.7988674573112071

EXPECTED_TOP_SENSORS = [
    "MQ2",
    "MQ135",
    "MQ3"
]


# ==========================================
# 2. LOAD DATASET
# ==========================================

def load_sample():

    print("=== MEMBACA DATASET ===")

    if not EXCEL_PATH.exists():
        raise FileNotFoundError(
            f"Dataset tidak ditemukan: {EXCEL_PATH}"
        )

    df = pd.read_excel(
        EXCEL_PATH,
        sheet_name="Main",
        header=1
    )

    df.columns = df.columns.astype(str).str.strip()

    required_columns = ["Kode Teh"] + SENSOR_COLS

    missing_columns = [
        col for col in required_columns
        if col not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Kolom dataset tidak ditemukan: {missing_columns}"
        )

    sample = df[
        df["Kode Teh"]
        .astype(str)
        .str.strip()
        .str.upper()
        == SAMPLE_ID.upper()
    ].copy()

    if len(sample) != 60:
        raise ValueError(
            f"Jumlah pembacaan {SAMPLE_ID} "
            f"harus 60, ditemukan {len(sample)}"
        )

    sensor_data = sample[SENSOR_COLS].apply(
        pd.to_numeric,
        errors="raise"
    )

    if sensor_data.isna().any().any():
        raise ValueError(
            "Terdapat nilai sensor kosong pada dataset."
        )

    if not np.isfinite(sensor_data.to_numpy()).all():
        raise ValueError(
            "Terdapat nilai sensor tidak valid (NaN/Inf)."
        )

    readings = sensor_data.to_dict(
        orient="records"
    )

    print("Sample ID:", SAMPLE_ID)
    print("Jumlah pembacaan:", len(readings))
    print("Jumlah sensor:", len(SENSOR_COLS))
    print("[OK] Dataset berhasil dibaca!\n")

    return readings


# ==========================================
# 3. KIRIM DATA KE FASTAPI
# ==========================================

def request_prediction(readings):

    payload = {
        "sample_id": SAMPLE_ID,
        "readings": readings
    }

    print("=== MENGIRIM DATA KE FASTAPI ===")
    print("Endpoint:", API_URL)

    try:
        response = requests.post(
            API_URL,
            json=payload,
            timeout=120
        )

        response.raise_for_status()

    except requests.exceptions.ConnectionError as error:
        raise RuntimeError(
            "Tidak dapat terhubung ke FastAPI. "
            "Pastikan server berjalan di port 8001."
        ) from error

    except requests.exceptions.Timeout as error:
        raise RuntimeError(
            "FastAPI tidak merespons sebelum timeout."
        ) from error

    except requests.exceptions.HTTPError as error:
        raise RuntimeError(
            f"FastAPI mengembalikan HTTP "
            f"{response.status_code}:\n"
            f"{response.text}"
        ) from error

    result = response.json()

    print("[OK] Respons FastAPI diterima!\n")

    return result


# ==========================================
# 4. VALIDASI RANDOM FOREST
# ==========================================

def validate_prediction(result):

    prediction = result["prediction"]

    category = prediction["predicted_category"]
    probability = prediction["aggregated_probability"]
    number_of_readings = prediction["number_of_readings"]
    class_probabilities = prediction["class_probabilities"]

    assert category == EXPECTED_CATEGORY, (
        f"Prediksi tidak sesuai. "
        f"Expected: {EXPECTED_CATEGORY}, "
        f"Actual: {category}"
    )

    assert abs(
        probability - EXPECTED_PROBABILITY
    ) < 1e-6, (
        "Probabilitas tidak sesuai hasil Colab."
    )

    assert number_of_readings == 60

    assert len(class_probabilities) == 5

    assert abs(
        sum(class_probabilities.values()) - 1.0
    ) < 1e-6

    print("[OK] Prediksi Random Forest valid!")

    return prediction


# ==========================================
# 5. VALIDASI SHAP
# ==========================================

def validate_shap(result, prediction):

    xai = result["explainability"]

    sensors = xai["sensors"]

    assert xai["method"] == "SHAP"

    assert (
        xai["explained_class"]
        == prediction["predicted_category"]
    )

    assert xai["additivity_valid"] is True

    assert len(sensors) == 10

    reconstructed = xai["reconstructed_probability"]

    assert abs(
        reconstructed
        - prediction["aggregated_probability"]
    ) < 1e-6

    # Validasi sensor unik dan urutan kontribusi
    sensor_names = [
        item["sensor"] for item in sensors
    ]

    assert set(sensor_names) == set(SENSOR_COLS)

    shap_values = [
        abs(item["shap_value"])
        for item in sensors
    ]

    assert shap_values == sorted(
        shap_values,
        reverse=True
    )

    top_sensors = sensor_names[:3]

    assert top_sensors == EXPECTED_TOP_SENSORS, (
        f"Sensor dominan tidak sesuai: {top_sensors}"
    )

    print("[OK] SHAP additivity valid!")
    print("[OK] Sensor dominan sesuai Colab!")

    return xai, top_sensors


# ==========================================
# 6. VALIDASI KNOWLEDGE BASE
# ==========================================

def validate_knowledge_base(result, top_sensors):

    scientific = result["scientific_context"]

    sensor_analysis = scientific["sensor_analysis"]
    aroma_literature = scientific["aroma_literature"]
    evidence_rules = scientific["evidence_rules"]

    assert len(sensor_analysis) == 3

    kb_sensor_names = [
        item["sensor"]
        for item in sensor_analysis
    ]

    assert kb_sensor_names == top_sensors

    for item in sensor_analysis:

        assert item["target_gases"], (
            f"Gas target kosong: {item['sensor']}"
        )

        assert item["reference"], (
            f"Referensi kosong: {item['sensor']}"
        )

    assert (
        aroma_literature["status"]
        == "general_reference_only"
    )

    assert (
        aroma_literature["sample_compounds_verified"]
        is False
    )

    compounds = aroma_literature["compounds"]

    assert len(compounds) >= 15

    assert all(
        compound["references"]
        for compound in compounds
    )

    assert (
        evidence_rules["do_not_claim_compound_detection_from_shap"]
        is True
    )

    assert (
        evidence_rules["require_references_for_chemical_claims"]
        is True
    )

    print("[OK] Knowledge Base sensor valid!")
    print("[OK] Knowledge Base aroma valid!")
    print("[OK] Evidence rules valid!")

    return scientific


# ==========================================
# 7. TAMPILKAN HASIL
# ==========================================

def print_summary(prediction, xai, scientific):

    print("\n" + "=" * 50)
    print("HASIL VALIDASI INTEGRASI T-NOSE")
    print("=" * 50)

    print(
        "Prediksi kategori:",
        prediction["predicted_category"]
    )

    print(
        "Probabilitas:",
        f"{prediction['aggregated_probability']:.4%}"
    )

    print(
        "Jumlah pembacaan:",
        prediction["number_of_readings"]
    )

    print("\nProbabilitas setiap kelas:")

    for category, probability in (
        prediction["class_probabilities"].items()
    ):
        print(
            f"  {category}: {probability:.4%}"
        )

    print("\nTop 3 sensor berdasarkan SHAP:")

    for index, sensor in enumerate(
        xai["sensors"][:3],
        start=1
    ):
        print(
            f"  {index}. {sensor['sensor']} "
            f"| SHAP: {sensor['shap_value']:+.6f} "
            f"| {sensor['direction']}"
        )

    print(
        "\nSHAP additivity:",
        xai["additivity_valid"]
    )

    print(
        "Jumlah senyawa referensi:",
        len(
            scientific["aroma_literature"]["compounds"]
        )
    )

    print(
        "Status literatur aroma:",
        scientific["aroma_literature"]["status"]
    )

    print(
        "Senyawa sampel terverifikasi:",
        scientific["aroma_literature"][
            "sample_compounds_verified"
        ]
    )

    print("\n" + "=" * 50)
    print("STATUS: INTEGRASI BERHASIL!")
    print("=" * 50)


# ==========================================
# 8. MAIN PROGRAM
# ==========================================

def main():

    readings = load_sample()

    result = request_prediction(readings)

    # Menyimpan hasil lengkap untuk pemeriksaan
    output_path = BASE_DIR / "test_api_result.json"

    with open(
        output_path,
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(
            result,
            file,
            indent=2,
            ensure_ascii=False
        )

    print(
        "Hasil respons disimpan ke:",
        output_path
    )

    print("\n=== VALIDASI ===")

    prediction = validate_prediction(result)

    xai, top_sensors = validate_shap(
        result,
        prediction
    )

    scientific = validate_knowledge_base(
        result,
        top_sensors
    )

    print_summary(
        prediction,
        xai,
        scientific
    )


if __name__ == "__main__":
    main()
