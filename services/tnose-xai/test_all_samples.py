
# ==========================================
# STEP 56 - TEST ALL 27 TEA SAMPLES
# Random Forest + SHAP + Knowledge Base
# ==========================================

import json
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score
)


# ==========================================
# 1. KONFIGURASI
# ==========================================

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent.parent

EXCEL_PATH = (
    PROJECT_DIR / "Dataset e-nose 10 gas sensors (1).xlsx"
)

API_URL = "http://127.0.0.1:8001/api/predict"

OUTPUT_DIR = BASE_DIR / "all_samples_results"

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

CLASS_LABELS = ["A", "C", "D", "E", "F"]

EXPECTED_SAMPLE_COUNT = 27
EXPECTED_READINGS = 60


# ==========================================
# 2. MEMBACA DAN VALIDASI DATASET
# ==========================================

def load_dataset():

    if not EXCEL_PATH.exists():
        raise FileNotFoundError(
            f"Dataset tidak ditemukan: {EXCEL_PATH}"
        )

    df = pd.read_excel(
        EXCEL_PATH,
        sheet_name="Main",
        header=1
    )

    df.columns = (
        df.columns.astype(str).str.strip()
    )

    required = [
        "Kode Teh",
        "Kategori"
    ] + SENSOR_COLS

    missing = [
        col for col in required
        if col not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Kolom tidak ditemukan: {missing}"
        )

    df["Kode Teh"] = (
        df["Kode Teh"]
        .astype(str)
        .str.strip()
        .str.upper()
    )

    df["Kategori"] = (
        df["Kategori"]
        .astype(str)
        .str.strip()
        .str.upper()
    )

    if df[["Kode Teh", "Kategori"]].isna().any().any():
        raise ValueError(
            "Ada kode teh atau kategori kosong."
        )

    if not df["Kategori"].isin(CLASS_LABELS).all():
        bad_labels = df.loc[
            ~df["Kategori"].isin(CLASS_LABELS),
            "Kategori"
        ].unique().tolist()

        raise ValueError(
            f"Kategori tidak dikenal: {bad_labels}"
        )

    df[SENSOR_COLS] = df[SENSOR_COLS].apply(
        pd.to_numeric,
        errors="raise"
    )

    if not np.isfinite(
        df[SENSOR_COLS].to_numpy(dtype=float)
    ).all():
        raise ValueError(
            "Dataset mengandung nilai sensor NaN/Inf."
        )

    sample_count = df["Kode Teh"].nunique()

    if sample_count != EXPECTED_SAMPLE_COUNT:
        raise ValueError(
            f"Jumlah sampel harus "
            f"{EXPECTED_SAMPLE_COUNT}, "
            f"ditemukan {sample_count}"
        )

    print("=== DATASET TESTING ===")
    print("Jumlah sampel:", sample_count)
    print("Jumlah pembacaan:", len(df))
    print("Jumlah sensor:", len(SENSOR_COLS))

    return df


# ==========================================
# 3. KIRIM KE FASTAPI
# ==========================================

def predict_sample(session, sample_id, sample_df):

    readings = (
        sample_df[SENSOR_COLS]
        .astype(float)
        .to_dict(orient="records")
    )

    payload = {
        "sample_id": sample_id,
        "readings": readings
    }

    response = session.post(
        API_URL,
        json=payload,
        timeout=120
    )

    response.raise_for_status()

    return response.json()


# ==========================================
# 4. VALIDASI RESPONSE API
# ==========================================

def validate_response(result, sample_id):

    if result["sample_id"] != sample_id:
        raise ValueError(
            f"Sample ID tidak sesuai: {sample_id}"
        )

    prediction = result["prediction"]
    xai = result["explainability"]
    scientific = result["scientific_context"]

    predicted = prediction["predicted_category"]

    if predicted not in CLASS_LABELS:
        raise ValueError(
            f"Prediksi tidak dikenal: {predicted}"
        )

    if prediction["number_of_readings"] != 60:
        raise ValueError(
            "Jumlah pembacaan API bukan 60."
        )

    probabilities = prediction["class_probabilities"]

    if set(probabilities) != set(CLASS_LABELS):
        raise ValueError(
            "Daftar probabilitas kelas tidak lengkap."
        )

    if not np.isclose(
        sum(probabilities.values()),
        1.0,
        atol=1e-6
    ):
        raise ValueError(
            "Jumlah probabilitas kelas bukan 1."
        )

    if not np.isclose(
        probabilities[predicted],
        prediction["aggregated_probability"],
        atol=1e-6
    ):
        raise ValueError(
            "Probabilitas prediksi tidak konsisten."
        )

    if xai["explained_class"] != predicted:
        raise ValueError(
            "Kelas SHAP tidak sama dengan prediksi."
        )

    if xai["additivity_valid"] is not True:
        raise ValueError(
            "SHAP additivity tidak valid."
        )

    if not np.isclose(
        xai["reconstructed_probability"],
        prediction["aggregated_probability"],
        atol=1e-6
    ):
        raise ValueError(
            "Rekonstruksi SHAP tidak sesuai."
        )

    sensors = xai["sensors"]

    sensor_names = [
        item["sensor"] for item in sensors
    ]

    if (
        len(sensors) != 10
        or set(sensor_names) != set(SENSOR_COLS)
    ):
        raise ValueError(
            "Jumlah atau identitas sensor SHAP salah."
        )

    top_sensors = sensors[:3]

    kb_sensors = scientific["sensor_analysis"]

    if [
        item["sensor"] for item in kb_sensors
    ] != [
        item["sensor"] for item in top_sensors
    ]:
        raise ValueError(
            "Sensor dominan SHAP tidak cocok dengan KB."
        )

    for sensor in kb_sensors:
        if not sensor.get("reference"):
            raise ValueError(
                f"Referensi kosong: {sensor['sensor']}"
            )

    aroma = scientific["aroma_literature"]

    if (
        aroma["sample_compounds_verified"]
        is not False
    ):
        raise ValueError(
            "Status verifikasi senyawa tidak sesuai."
        )

    if aroma["status"] != "general_reference_only":
        raise ValueError(
            "Status literatur aroma tidak sesuai."
        )

    return True


# ==========================================
# 5. TEST SELURUH SAMPEL
# ==========================================

def main():

    df = load_dataset()

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    results = []
    failures = []

    session = requests.Session()

    groups = df.groupby(
        "Kode Teh",
        sort=True
    )

    print("\n=== PENGUJIAN 27 SAMPEL ===\n")

    for index, (sample_id, sample_df) in enumerate(
        groups,
        start=1
    ):

        try:
            if len(sample_df) != EXPECTED_READINGS:
                raise ValueError(
                    f"Jumlah pembacaan "
                    f"{len(sample_df)}, seharusnya 60"
                )

            actual_categories = (
                sample_df["Kategori"].unique()
            )

            if len(actual_categories) != 1:
                raise ValueError(
                    "Satu sampel memiliki lebih "
                    "dari satu kategori aktual."
                )

            actual_category = str(
                actual_categories[0]
            )

            response = predict_sample(
                session,
                sample_id,
                sample_df
            )

            validate_response(
                response,
                sample_id
            )

            prediction = response["prediction"]
            xai = response["explainability"]

            predicted_category = (
                prediction["predicted_category"]
            )

            probability = float(
                prediction["aggregated_probability"]
            )

            correct = (
                predicted_category == actual_category
            )

            top_sensors = [
                item["sensor"]
                for item in xai["sensors"][:3]
            ]

            result = {
                "sample_id": sample_id,
                "actual_category": actual_category,
                "predicted_category": predicted_category,
                "correct": correct,
                "probability": probability,
                "number_of_readings": len(sample_df),
                "shap_additivity_valid": xai[
                    "additivity_valid"
                ],
                "top_1_sensor": top_sensors[0],
                "top_2_sensor": top_sensors[1],
                "top_3_sensor": top_sensors[2]
            }

            for cls in CLASS_LABELS:
                result[f"prob_{cls}"] = (
                    prediction["class_probabilities"][cls]
                )

            results.append(result)

            # Simpan output lengkap tiap sampel.
            safe_id = sample_id.replace(" ", "_")

            output_file = (
                OUTPUT_DIR
                / f"{safe_id}_api_result.json"
            )

            with open(
                output_file,
                "w",
                encoding="utf-8"
            ) as file:
                json.dump(
                    {
                        "actual_category": actual_category,
                        "api_result": response
                    },
                    file,
                    indent=2,
                    ensure_ascii=False
                )

            status = "BENAR" if correct else "SALAH"

            print(
                f"[{index:02d}/27] "
                f"{sample_id} | "
                f"Aktual: {actual_category} | "
                f"Prediksi: {predicted_category} | "
                f"Prob: {probability:.2%} | "
                f"{status} | "
                f"SHAP: VALID"
            )

        except Exception as error:

            failures.append({
                "sample_id": sample_id,
                "error": str(error)
            })

            print(
                f"[{index:02d}/27] "
                f"{sample_id} | ERROR: {error}"
            )

    session.close()

    # ======================================
    # 6. SIMPAN RINGKASAN
    # ======================================

    summary_df = pd.DataFrame(results)

    summary_path = (
        OUTPUT_DIR / "summary_27_samples.csv"
    )

    summary_df.to_csv(
        summary_path,
        index=False,
        encoding="utf-8-sig"
    )

    failure_path = (
        OUTPUT_DIR / "failures.json"
    )

    with open(
        failure_path,
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(
            failures,
            file,
            indent=2,
            ensure_ascii=False
        )

    print("\n" + "=" * 50)
    print("HASIL PENGUJIAN SELURUH SAMPEL")
    print("=" * 50)

    print("Berhasil diuji:", len(results))
    print("Gagal diproses:", len(failures))

    if results:

        y_true = summary_df[
            "actual_category"
        ].tolist()

        y_pred = summary_df[
            "predicted_category"
        ].tolist()

        accuracy = accuracy_score(
            y_true,
            y_pred
        )

        macro_f1 = f1_score(
            y_true,
            y_pred,
            labels=CLASS_LABELS,
            average="macro",
            zero_division=0
        )

        print(
            f"\nAccuracy: {accuracy:.2%}"
        )

        print(
            f"Macro F1: {macro_f1:.4f}"
        )

        print("\nClassification Report:")
        print(
            classification_report(
                y_true,
                y_pred,
                labels=CLASS_LABELS,
                zero_division=0
            )
        )

        print("Confusion Matrix:")
        print(
            confusion_matrix(
                y_true,
                y_pred,
                labels=CLASS_LABELS
            )
        )

        incorrect = summary_df[
            ~summary_df["correct"]
        ]

        print("\nSampel salah klasifikasi:")

        if incorrect.empty:
            print("Tidak ada.")
        else:
            for _, row in incorrect.iterrows():
                print(
                    f"- {row['sample_id']}: "
                    f"{row['actual_category']} -> "
                    f"{row['predicted_category']}"
                )

        print(
            "\nSHAP valid:",
            int(
                summary_df[
                    "shap_additivity_valid"
                ].sum()
            ),
            "/",
            len(summary_df)
        )

    print("\nFile ringkasan:", summary_path)
    print("Folder hasil:", OUTPUT_DIR)

    if failures:
        raise RuntimeError(
            "Sebagian pengujian gagal. "
            "Periksa failures.json."
        )

    if len(results) != EXPECTED_SAMPLE_COUNT:
        raise RuntimeError(
            "Jumlah sampel yang berhasil tidak 27."
        )

    print(
        "\nSTATUS: PENGUJIAN 27 SAMPEL SELESAI!"
    )


if __name__ == "__main__":
    main()
