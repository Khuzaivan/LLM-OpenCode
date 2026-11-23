
# ==========================================
# STEP 54 - GEMINI + XAI + GC-MS + TEA WHEEL
# T-Nose Scientific Explanation System
# ==========================================

import json
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types


# ==========================================
# 1. PATH DAN KONFIGURASI
# ==========================================

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent.parent
KB_DIR = BASE_DIR / "knowledge_base"

ENV_PATH = PROJECT_DIR / ".env"
INPUT_PATH = BASE_DIR / "test_api_result.json"
OUTPUT_PATH = BASE_DIR / "gemini_explanation.json"

AROMA_PATH = KB_DIR / "aroma_compounds.json"
WHEEL_PATH = KB_DIR / "aroma_wheel_mapping.json"
RULES_PATH = KB_DIR / "evidence_rules.json"

load_dotenv(ENV_PATH)


# ==========================================
# 2. MEMBACA JSON
# ==========================================

def load_json(path):
    if not path.exists():
        raise FileNotFoundError(
            f"File tidak ditemukan: {path}"
        )

    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


# ==========================================
# 3. VALIDASI DAN GABUNGKAN DATA AROMA
# ==========================================

def build_aroma_context():

    aroma_kb = load_json(AROMA_PATH)
    wheel_kb = load_json(WHEEL_PATH)

    aroma_compounds = aroma_kb["compounds"]
    wheel_compounds = wheel_kb["compounds"]

    wheel_index = {
        item["compound_id"]: item
        for item in wheel_compounds
    }

    if len(wheel_index) != len(wheel_compounds):
        raise ValueError(
            "Ada compound_id duplikat pada Tea Wheel."
        )

    allowed_categories = set(
        wheel_kb["categories"]
    )

    combined = []

    for compound in aroma_compounds:

        compound_id = compound["compound_id"]

        if compound_id not in wheel_index:
            raise ValueError(
                f"Senyawa {compound_id} tidak ada "
                "dalam Tea Wheel Mapping."
            )

        wheel_item = wheel_index[compound_id]

        if (
            wheel_item["compound_name"]
            != compound["compound_name"]
        ):
            raise ValueError(
                f"Nama senyawa tidak cocok: {compound_id}"
            )

        categories = wheel_item["wheel_categories"]

        if not set(categories).issubset(
            allowed_categories
        ):
            raise ValueError(
                f"Kategori tidak dikenal: {compound_id}"
            )

        descriptors = compound.get(
            "aroma_descriptors", []
        )

        if not descriptors and categories:
            raise ValueError(
                f"{compound_id} punya kategori wheel "
                "tetapi tidak punya deskriptor."
            )

        combined.append({
            "compound_id": compound_id,
            "compound_name": compound["compound_name"],
            "compound_family": compound.get(
                "compound_family"
            ),
            "aroma_descriptors": descriptors,
            "wheel_categories": categories,
            "mapping_status": wheel_item[
                "mapping_status"
            ],
            "references": compound.get(
                "references", []
            ),
            "verified_in_tnose_sample": False
        })

    if len(combined) != len(wheel_compounds):
        raise ValueError(
            "Jumlah data aroma dan wheel tidak sama."
        )

    return {
        "source": "Literatur ilmiah dan Tea Tasting Wheel",
        "evidence_scope": "general_literature",
        "sample_aroma_verified": False,
        "sample_compounds_verified": False,
        "wheel_reference": wheel_kb[
            "wheel_reference"
        ],
        "compounds": combined
    }


# ==========================================
# 4. MENYIAPKAN KONTEKS GEMINI
# ==========================================

def prepare_context(result):

    prediction = result["prediction"]
    xai = result["explainability"]
    scientific = result["scientific_context"]

    rules = load_json(RULES_PATH)

    if not xai["additivity_valid"]:
        raise ValueError(
            "SHAP additivity tidak valid."
        )

    if (
        xai["explained_class"]
        != prediction["predicted_category"]
    ):
        raise ValueError(
            "Kelas SHAP dan prediksi tidak cocok."
        )

    return {
        "sample_id": result["sample_id"],

        "prediction": prediction,

        "shap_analysis": {
            "explained_class": xai["explained_class"],
            "base_value": xai["base_value"],
            "additivity_valid": xai[
                "additivity_valid"
            ],
            "top_sensors": scientific[
                "sensor_analysis"
            ]
        },

        "aroma_knowledge": build_aroma_context(),

        "evidence_rules": rules["global_rules"],

        "scientific_conclusion": scientific[
            "scientific_conclusion"
        ]
    }


# ==========================================
# 5. ATURAN ILMIAH UNTUK GEMINI
# ==========================================

SYSTEM_INSTRUCTION = """
Kamu adalah asisten ilmiah untuk proyek
T-Nose: klasifikasi kualitas teh berbasis
Random Forest, SHAP, dan literatur aroma.

ATURAN MUTLAK:

1. Gunakan bahasa Indonesia yang sederhana.

2. Prediksi A-F merupakan kategori kualitas
   dari model, BUKAN kategori aroma.

3. SHAP menjelaskan kontribusi sensor
   terhadap probabilitas kelas model.

4. SHAP BUKAN alat identifikasi molekul.

5. Sensitivitas sensor terhadap gas tertentu
   TIDAK membuktikan gas tersebut terdapat
   pada sampel.

6. Literature GC-MS dan GC-E-Nose membahas
   sampel dalam penelitian lain.
   Jangan menganggap hasil tersebut sebagai
   pengukuran sampel T-Nose saat ini.

7. Tea Aroma Wheel hanya digunakan untuk
   menyelaraskan deskriptor aroma.

8. Jangan mengatakan sampel GM 646
   beraroma floral, fruity, grassy, nutty,
   atau aroma lainnya tanpa bukti langsung.

9. Jangan membuat persentase probabilitas
   untuk masing-masing karakter aroma.

10. Jangan menyatakan molekul seperti
    linalool atau hexanal sudah terdeteksi
    pada sampel yang sedang dijelaskan.

11. Jangan mengarang DOI, judul jurnal,
    gas target, ataupun deskriptor aroma.

12. Jelaskan apa yang diketahui dan
    apa yang belum dapat dipastikan.

13. Saat membahas senyawa, tegaskan bahwa
    informasi tersebut berasal dari
    penelitian teh lain.

14. Jangan menyamakan kategori kualitas
    antar penelitian yang berbeda.

15. Jika bukti pengukuran aroma spesifik
    tidak ada, tuliskan bahwa karakter
    aroma sampel belum terverifikasi.

Semua kesimpulan harus mengikuti konteks
yang diberikan oleh program.
"""


# ==========================================
# 6. MEMANGGIL GEMINI
# ==========================================

def explain_with_gemini(context):

    api_key = os.getenv("GOOGLE_API_KEY")
    model_name = os.getenv(
        "GEMINI_MODEL",
        "gemini-2.5-flash"
    )

    if not api_key or api_key.startswith(
        "isi_api_key"
    ):
        raise RuntimeError(
            "GOOGLE_API_KEY belum dikonfigurasi."
        )

    client = genai.Client(api_key=api_key)

    prompt = f"""
Jelaskan hasil analisis T-Nose di bawah ini
menggunakan aturan ilmiah yang tersedia.

KONTEKS JSON:
{json.dumps(context, ensure_ascii=False, indent=2)}

Kembalikan satu JSON object dengan field:

1. sample_id: string

2. kategori_prediksi: string

3. ringkasan: string
   Penjelasan singkat hasil Random Forest.

4. kontribusi_sensor: array
   Tepat 3 object, masing-masing:
   - sensor: string
   - penjelasan: string
   - sumber: string

5. konteks_aroma_literatur: string
   Jelaskan beberapa kelompok aroma
   dari literatur dan Tea Aroma Wheel.
   Sebutkan bahwa ini BUKAN aroma
   yang terverifikasi pada sampel.

6. sumber_aroma: array of objects
   - judul: string
   - doi: string

   Gunakan hanya judul dan DOI yang
   ada di konteks.

7. keterbatasan: string

8. status_verifikasi_aroma: string
   Harus tepat "belum_terverifikasi".

Penjelasan kontribusi sensor harus sesuai
arah dan nilai SHAP yang diberikan.

Jangan memilih satu karakter aroma sebagai
aroma paling mungkin untuk sampel.

Jangan menambahkan informasi kimia yang
tidak terdapat dalam konteks JSON.
"""

    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.2,
            response_mime_type="application/json"
        )
    )

    if not response.text:
        raise RuntimeError(
            "Gemini tidak mengembalikan respons."
        )

    return json.loads(response.text)


# ==========================================
# 7. VALIDASI HASIL GEMINI
# ==========================================

def validate_explanation(explanation, context):

    required_fields = [
        "sample_id",
        "kategori_prediksi",
        "ringkasan",
        "kontribusi_sensor",
        "konteks_aroma_literatur",
        "sumber_aroma",
        "keterbatasan",
        "status_verifikasi_aroma"
    ]

    for field in required_fields:
        if field not in explanation:
            raise ValueError(
                f"Field Gemini tidak ada: {field}"
            )

    assert explanation["sample_id"] == (
        context["sample_id"]
    )

    assert explanation["kategori_prediksi"] == (
        context["prediction"]["predicted_category"]
    )

    assert (
        explanation["status_verifikasi_aroma"]
        == "belum_terverifikasi"
    )

    expected_sensors = [
        item["sensor"]
        for item in context[
            "shap_analysis"
        ]["top_sensors"]
    ]

    received_sensors = [
        item["sensor"]
        for item in explanation[
            "kontribusi_sensor"
        ]
    ]

    assert received_sensors == expected_sensors

    # Sumber sensor wajib berasal dari KB.
    for generated, original in zip(
        explanation["kontribusi_sensor"],
        context["shap_analysis"]["top_sensors"]
    ):
        reference = original["reference"]

        if reference["document"] not in (
            generated["sumber"]
        ):
            raise ValueError(
                f"Sumber sensor tidak sesuai: "
                f"{original['sensor']}"
            )

    # Validasi pasangan judul dan DOI.
    allowed_sources = {
        (
            reference["title"],
            reference["doi"]
        )
        for compound in context[
            "aroma_knowledge"
        ]["compounds"]
        for reference in compound["references"]
        if reference.get("title")
        and reference.get("doi")
    }

    for source in explanation["sumber_aroma"]:
        pair = (
            source["judul"],
            source["doi"]
        )

        if pair not in allowed_sources:
            raise ValueError(
                f"Sumber aroma tidak ada di KB: {pair}"
            )

    return True


# ==========================================
# 8. RINGKASAN WHEEL DARI DATA TERVERIFIKASI
# ==========================================

def build_wheel_summary(context):

    categories = {}

    for compound in context[
        "aroma_knowledge"
    ]["compounds"]:

        for category in compound[
            "wheel_categories"
        ]:
            categories.setdefault(
                category, []
            ).append(
                compound["compound_name"]
            )

    return {
        "scope": "literature_only",
        "is_sample_prediction": False,
        "categories": categories
    }


# ==========================================
# 9. MAIN PROGRAM
# ==========================================

def main():

    print("=== T-NOSE GEMINI + TEA WHEEL ===")

    result = load_json(INPUT_PATH)

    context = prepare_context(result)

    print("Sample:", context["sample_id"])

    print(
        "Prediksi:",
        context["prediction"]["predicted_category"]
    )

    print(
        "Jumlah senyawa referensi:",
        len(context["aroma_knowledge"]["compounds"])
    )

    print("Mengirim konteks ke Gemini...")

    explanation = explain_with_gemini(context)

    validate_explanation(
        explanation,
        context
    )

    # Bagian ini dibuat langsung oleh Python,
    # bukan dikarang oleh Gemini.
    explanation["aroma_wheel_reference"] = (
        build_wheel_summary(context)
    )

    with open(
        OUTPUT_PATH,
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(
            explanation,
            file,
            indent=2,
            ensure_ascii=False
        )

    print("\n=== HASIL GEMINI ===")

    print(
        json.dumps(
            explanation,
            indent=2,
            ensure_ascii=False
        )
    )

    print("\n[OK] Respons JSON valid!")
    print("[OK] Referensi sensor diperiksa!")
    print("[OK] DOI dan judul sumber diperiksa!")
    print("[OK] Tea Aroma Wheel terintegrasi!")

    print("\nOutput:", OUTPUT_PATH)

    print(
        "\nSTATUS: GEMINI + TEA WHEEL BERHASIL!"
    )


if __name__ == "__main__":
    main()
