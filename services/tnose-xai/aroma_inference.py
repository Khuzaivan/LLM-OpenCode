
# ==========================================
# STEP 60 - T-NOSE AROMA INFERENCE ENGINE
# Sensor XAI + Literature + Tea Aroma Wheel
# ==========================================

import json
import sys
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
KB_DIR = BASE_DIR / "knowledge_base"

RESULTS_DIR = BASE_DIR / "all_samples_results"
OUTPUT_DIR = BASE_DIR / "aroma_inference_results"

AROMA_PATH = KB_DIR / "aroma_compounds.json"
WHEEL_PATH = KB_DIR / "aroma_wheel_mapping.json"


def read_json(path):
    if not path.exists():
        raise FileNotFoundError(
            f"File tidak ditemukan: {path}"
        )

    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def load_sample(sample_id):
    filename = sample_id.replace(" ", "_")
    path = RESULTS_DIR / f"{filename}_api_result.json"

    data = read_json(path)

    result = data["api_result"]

    if result["sample_id"] != sample_id:
        raise ValueError("Sample ID tidak cocok.")

    if result["explainability"]["additivity_valid"] is not True:
        raise ValueError("Validasi SHAP gagal.")

    return data


def get_dominant_sensors(result):
    scientific = result["scientific_context"]
    explainability = result["explainability"]

    shap_sensors = explainability["sensors"][:3]
    kb_sensors = scientific["sensor_analysis"]

    shap_names = [
        item["sensor"] for item in shap_sensors
    ]

    kb_names = [
        item["sensor"] for item in kb_sensors
    ]

    if shap_names != kb_names:
        raise ValueError(
            "Sensor SHAP dan Knowledge Base tidak cocok."
        )

    output = []

    for item in kb_sensors:
        output.append({
            "sensor": item["sensor"],
            "sensor_knowledge": item,
            "evidence_level": "sensor_literature",
            "aroma_identification": False
        })

    return output


def build_literature_categories():
    aroma_kb = read_json(AROMA_PATH)
    wheel_kb = read_json(WHEEL_PATH)

    compounds = aroma_kb["compounds"]
    wheel_compounds = wheel_kb["compounds"]

    wheel_index = {
        item["compound_id"]: item
        for item in wheel_compounds
    }

    if len(wheel_index) != len(wheel_compounds):
        raise ValueError("ID duplikat pada Tea Wheel.")

    categories = {
        name: []
        for name in wheel_kb["categories"]
    }

    unmapped = []

    for compound in compounds:
        compound_id = compound["compound_id"]

        if compound_id not in wheel_index:
            raise ValueError(
                f"Senyawa {compound_id} tidak ada di wheel."
            )

        mapping = wheel_index[compound_id]

        if (
            mapping["compound_name"].casefold()
            != compound["compound_name"].casefold()
        ):
            raise ValueError(
                f"Nama senyawa tidak cocok: {compound_id}"
            )

        descriptors = compound.get(
            "aroma_descriptors", []
        )

        wheel_categories = mapping.get(
            "wheel_categories", []
        )

        if wheel_categories and not descriptors:
            raise ValueError(
                f"Deskriptor kosong: {compound_id}"
            )

        record = {
            "compound_id": compound_id,
            "compound_name": compound["compound_name"],
            "aroma_descriptors": descriptors,
            "references": compound.get("references", []),
            "evidence_scope": "literature_only"
        }

        if not wheel_categories:
            unmapped.append(record)
            continue

        for category in wheel_categories:
            if category not in categories:
                raise ValueError(
                    f"Kategori tidak dikenal: {category}"
                )

            categories[category].append(record)

    return {
        "wheel_reference": wheel_kb["wheel_reference"],
        "categories": {
            key: value
            for key, value in categories.items()
            if value
        },
        "unmapped_compounds": unmapped
    }


def generate_aroma_report(sample_id):
    sample = load_sample(sample_id)

    api_result = sample["api_result"]

    prediction = api_result["prediction"]

    dominant_sensors = get_dominant_sensors(
        api_result
    )

    literature = build_literature_categories()

    report = {
        "sample_id": sample_id,

        "actual_category": sample.get(
            "actual_category"
        ),

        "predicted_quality_category": prediction[
            "predicted_category"
        ],

        "quality_probability": prediction[
            "aggregated_probability"
        ],

        "dominant_sensors": dominant_sensors,

        "aroma_literature": literature,

        "aroma_inference": {
            "predicted_aroma": None,
            "aroma_confidence": None,
            "verification_status": "not_verified",
            "inference_status": "insufficient_direct_evidence",
            "reason": (
                "Sensor SHAP yang tersedia menjelaskan "
                "klasifikasi kualitas, bukan aroma. "
                "Literatur senyawa dan Tea Aroma Wheel "
                "belum memberikan hubungan empiris "
                "antara sampel ini dan aroma spesifik."
            )
        },

        "scientific_rules": {
            "shap_is_molecule_identification": False,
            "wheel_is_sample_measurement": False,
            "literature_is_sample_gcms": False,
            "may_claim_specific_sample_aroma": False
        }
    }

    return report


def main():
    sample_id = (
        " ".join(sys.argv[1:]).strip().upper()
        if len(sys.argv) > 1
        else "GM 646"
    )

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    print("=== T-NOSE AROMA INFERENCE ===")
    print("Sample:", sample_id)

    report = generate_aroma_report(sample_id)

    print(
        "Prediksi kualitas:",
        report["predicted_quality_category"]
    )

    print("\n=== SENSOR DOMINAN ===")

    for item in report["dominant_sensors"]:
        print("-", item["sensor"])

    print("\n=== REFERENSI TEA AROMA WHEEL ===")

    for category, compounds in report[
        "aroma_literature"
    ]["categories"].items():

        names = sorted({
            item["compound_name"]
            for item in compounds
        })

        print(
            category,
            "->",
            ", ".join(names)
        )

    print("\n=== STATUS INFERENSI ===")
    print(
        report["aroma_inference"]["inference_status"]
    )

    print(
        "Aroma spesifik:",
        report["aroma_inference"]["predicted_aroma"]
    )

    output_path = (
        OUTPUT_DIR
        / f"{sample_id.replace(' ', '_')}_aroma.json"
    )

    with open(
        output_path,
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(
            report,
            file,
            indent=2,
            ensure_ascii=False
        )

    print("\nOutput:", output_path)
    print("STATUS: AROMA EVIDENCE ENGINE BERHASIL!")


if __name__ == "__main__":
    main()
