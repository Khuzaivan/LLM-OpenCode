
# ==========================================
# STEP 43 - KNOWLEDGE BASE READER
# T-Nose XAI + Scientific References
# ==========================================

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
KB_DIR = BASE_DIR / "knowledge_base"


def load_json(filename):
    path = KB_DIR / filename

    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


# Membaca ketiga knowledge base
sensor_kb = load_json("sensor_knowledge.json")
aroma_kb = load_json("aroma_compounds.json")
evidence_rules = load_json("evidence_rules.json")

# Membuat indeks sensor untuk pencarian cepat
sensor_index = {
    sensor["sensor_id"]: sensor
    for sensor in sensor_kb["sensors"]
}


def get_sensor_knowledge(sensor_id):
    """Cari referensi ilmiah berdasarkan nama sensor."""
    return sensor_index.get(sensor_id)


def build_scientific_context(shap_sensors, top_n=3):
    """
    Menggabungkan sensor dominan SHAP
    dengan informasi sensitivitas sensor.

    Daftar senyawa aroma diperlakukan sebagai
    literatur umum, bukan hasil deteksi sampel.
    """

    sorted_sensors = sorted(
        shap_sensors,
        key=lambda s: abs(s["shap_value"]),
        reverse=True
    )

    top_sensors = sorted_sensors[:top_n]

    sensor_explanations = []

    for sensor in top_sensors:
        sensor_id = sensor["sensor"]

        knowledge = get_sensor_knowledge(sensor_id)

        if knowledge is None:
            raise ValueError(
                f"Referensi sensor {sensor_id} tidak ditemukan."
            )

        sensor_explanations.append({
            "sensor": sensor_id,
            "shap_value": sensor["shap_value"],
            "direction": sensor["direction"],
            "target_gases": knowledge.get(
                "target_gases", []
            ),
            "other_reported_responses": knowledge.get(
                "other_reported_responses",
                knowledge.get(
                    "other_gases_in_sensitivity_curve", []
                )
            ),
            "reference": knowledge.get("reference"),
            "limitations": knowledge.get("limitations")
        })

    return {
        "sensor_analysis": sensor_explanations,
        "aroma_literature": {
            "status": "general_reference_only",
            "compounds": aroma_kb["compounds"],
            "sample_compounds_verified": False
        },
        "evidence_rules": evidence_rules["global_rules"],
        "scientific_conclusion": (
            "Sensor dominan menunjukkan kontribusi "
            "terhadap prediksi model, bukan bukti "
            "identifikasi senyawa volatil. "
            "Literatur aroma hanya digunakan "
            "sebagai referensi umum sampai ada "
            "bukti tambahan yang menghubungkan "
            "respons sensor dengan senyawa "
            "pada sampel."
        )
    }


# ==========================================
# PENGUJIAN MENGGUNAKAN HASIL SHAP GM 646
# ==========================================

# Data contoh dari hasil SHAP Colab sebelumnya
shap_gm646 = [
    {
        "sensor": "MQ2",
        "shap_value": 0.10051918973893695,
        "direction": "mendukung"
    },
    {
        "sensor": "MQ135",
        "shap_value": 0.09826166193435729,
        "direction": "mendukung"
    },
    {
        "sensor": "MQ3",
        "shap_value": 0.08666433487321679,
        "direction": "mendukung"
    }
]

if __name__ == "__main__":

    result = build_scientific_context(shap_gm646)

    print("=== SCIENTIFIC CONTEXT GM 646 ===")

    for item in result["sensor_analysis"]:
        print("\nSensor:", item["sensor"])
        print("SHAP:", item["shap_value"])
        print("Gas target:", item["target_gases"])
        print("Referensi:", item["reference"])

    print("\n=== LITERATUR AROMA ===")
    print(
        "Jumlah senyawa referensi:",
        len(result["aroma_literature"]["compounds"])
    )
    print(
        "Status:",
        result["aroma_literature"]["status"]
    )

    print("\n=== KESIMPULAN ===")
    print(result["scientific_conclusion"])
