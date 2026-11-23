
# ==========================================
# STEP 58 - TEST GEMINI CORRECT VS INCORRECT
# T-Nose XAI + Scientific Knowledge Base
# ==========================================

import json
from pathlib import Path

from gemini_explainer import (
    prepare_context,
    explain_with_gemini,
    validate_explanation,
    build_wheel_summary
)


BASE_DIR = Path(__file__).resolve().parent
RESULTS_DIR = BASE_DIR / "all_samples_results"
OUTPUT_DIR = BASE_DIR / "gemini_case_results"

TEST_SAMPLES = ["GM 646", "GM 654"]


def load_case(sample_id):
    filename = sample_id.replace(" ", "_")
    path = RESULTS_DIR / f"{filename}_api_result.json"

    if not path.exists():
        raise FileNotFoundError(
            f"Hasil API belum ditemukan: {path}"
        )

    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def test_case(sample_id):
    data = load_case(sample_id)

    actual = data["actual_category"]
    api_result = data["api_result"]

    predicted = api_result[
        "prediction"
    ]["predicted_category"]

    correct = actual == predicted

    context = prepare_context(api_result)

    # Menambahkan label aktual dari dataset.
    # Ini bukan hasil prediksi Gemini.
    context["classification_audit"] = {
        "actual_category": actual,
        "predicted_category": predicted,
        "prediction_correct": correct,
        "required_interpretation": (
            "Jelaskan secara eksplisit perbedaan "
            "kategori aktual dan prediksi jika tidak "
            "sama. Jangan menganggap prediksi "
            "model sebagai label sebenarnya."
        )
    }

    context["scientific_conclusion"] += (
        f" Label aktual sampel adalah {actual}; "
        f"prediksi model adalah {predicted}. "
        + (
            "Prediksi sesuai label aktual."
            if correct else
            "Prediksi tidak sesuai label aktual. "
            "Kesalahan ini wajib diakui dalam narasi."
        )
    )

    print("\n" + "=" * 55)
    print("SAMPEL:", sample_id)
    print("AKTUAL:", actual)
    print("PREDIKSI:", predicted)
    print("BENAR:", correct)
    print("=" * 55)

    print("Meminta penjelasan dari Gemini...")

    explanation = explain_with_gemini(context)

    validate_explanation(explanation, context)

    # Informasi berikut dihitung Python,
    # bukan ditentukan oleh Gemini.
    explanation["evaluasi_klasifikasi"] = {
        "kategori_aktual": actual,
        "kategori_prediksi": predicted,
        "prediksi_benar": correct,
        "status": (
            "sesuai_label"
            if correct else
            "tidak_sesuai_label"
        )
    }

    explanation["aroma_wheel_reference"] = (
        build_wheel_summary(context)
    )

    explanation["catatan_ilmiah"] = (
        "Informasi GC-MS/GC-E-Nose adalah "
        "referensi penelitian lain. "
        "Tidak ada bukti identifikasi senyawa "
        "spesifik untuk sampel ini."
    )

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    filename = sample_id.replace(" ", "_")

    output_path = (
        OUTPUT_DIR / f"{filename}_gemini.json"
    )

    with open(
        output_path,
        "w",
        encoding="utf-8"
    ) as f:
        json.dump(
            explanation,
            f,
            indent=2,
            ensure_ascii=False
        )

    print("\nRINGKASAN GEMINI:")
    print(explanation["ringkasan"])

    print("\nKONTEKS AROMA:")
    print(
        explanation["konteks_aroma_literatur"]
    )

    print("\nKETERBATASAN:")
    print(explanation["keterbatasan"])

    print("\nSTATUS AROMA:")
    print(
        explanation["status_verifikasi_aroma"]
    )

    print("\nOUTPUT:", output_path)

    return {
        "sample_id": sample_id,
        "actual": actual,
        "predicted": predicted,
        "correct": correct,
        "gemini_structure_valid": True,
        "output": str(output_path)
    }


def main():
    print("=== STEP 58 - GEMINI CASE TEST ===")

    results = []

    for sample_id in TEST_SAMPLES:
        result = test_case(sample_id)
        results.append(result)

    print("\n" + "=" * 55)
    print("RINGKASAN PENGUJIAN GEMINI")
    print("=" * 55)

    for item in results:
        print(
            f"{item['sample_id']} | "
            f"Aktual: {item['actual']} | "
            f"Prediksi: {item['predicted']} | "
            f"Benar: {item['correct']} | "
            "JSON valid"
        )

    print(
        "\nSTATUS: PENGUJIAN GEMINI 2 SAMPEL SELESAI!"
    )


if __name__ == "__main__":
    main()
