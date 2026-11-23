# ==========================================
# STEP 52 - TEA AROMA WHEEL MAPPING
# T-Nose Scientific Knowledge Base
# ==========================================

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
KB_DIR = BASE_DIR / "knowledge_base"

COMPOUNDS_PATH = KB_DIR / "aroma_compounds.json"
OUTPUT_PATH = KB_DIR / "aroma_wheel_mapping.json"

# Kelompok utama pada Tea Aroma Wheel
WHEEL_CATEGORIES = [
    "Plants/Herbaceous",
    "Floral",
    "Milky",
    "Nutty",
    "Sweet",
    "Fire/Animal",
    "Fruit",
    "Marine",
    "Earthy"
]

# Deskriptor bersumber dari jurnal.
# Kategori di bawah adalah pemetaan kosakata
# terhadap Tea Aroma Wheel, bukan deteksi sampel.
#
# Istilah yang tidak cukup spesifik hanya
# dipetakan ke kategori luas.

MAPPINGS = {
    "Linalool": ["Floral"],
    "Geraniol": ["Floral"],
    "(Z)-Jasmone": ["Floral"],
    "Linalool oxide": ["Floral"],
    "Beta-ionone": ["Floral"],

    "Hexanal": [
        "Plants/Herbaceous",
        "Earthy"
    ],
    "Limonene": ["Fruit"],
    "2-Methylbutanal": [
        "Nutty",
        "Earthy"
    ],
    "1-Hexanol": [
        "Plants/Herbaceous",
        "Fruit"
    ],
    "2,3-Pentanedione": [
        "Milky",
        "Nutty",
        "Sweet"
    ],
    "Benzaldehyde": [
        "Nutty",
        "Sweet",
        "Earthy"
    ],

    # Empat senyawa berikut masih belum memiliki
    # deskriptor aroma terverifikasi dalam KB.
    "Benzyl alcohol": [],
    "Octanal": [],
    "Nonanal": [],
    "Decanal": []
}


def main():
    with open(
        COMPOUNDS_PATH,
        "r",
        encoding="utf-8"
    ) as f:
        kb = json.load(f)

    compounds = kb["compounds"]

    # Cek nama yang akan dipetakan
    names = {
        c["compound_name"]
        for c in compounds
    }

    assert len(compounds) == 15, (
        f"Target 15 senyawa, ditemukan {len(compounds)}"
    )

    assert names == set(MAPPINGS), (
        "Daftar senyawa tidak cocok dengan mapping. "
        f"Belum dipetakan: {names - set(MAPPINGS)}; "
        f"Tidak dikenal: {set(MAPPINGS) - names}"
    )

    results = []

    for compound in compounds:
        name = compound["compound_name"]
        categories = MAPPINGS[name]

        # Validasi kategori wheel
        for category in categories:
            assert category in WHEEL_CATEGORIES, (
                f"Kategori tidak dikenal: {category}"
            )

        descriptors = compound.get(
            "aroma_descriptors", []
        )

        # Tidak boleh memetakan jika deskriptor kosong
        if not descriptors:
            assert not categories

        status = (
            "mapped_from_literature_descriptors"
            if categories
            else "unmapped_insufficient_descriptors"
        )

        results.append({
            "compound_id": compound["compound_id"],
            "compound_name": name,
            "aroma_descriptors": descriptors,
            "wheel_categories": categories,
            "mapping_status": status,
            "mapping_basis": (
                "Interpretasi deskriptor literatur "
                "ke kategori Tea Aroma Wheel"
            ),
            "compound_verified_in_tnose_sample": False
        })

    output = {
        "name": "T-Nose Tea Aroma Wheel Mapping",
        "version": "1.0",
        "wheel_reference": "Tea-Tasting-Wheel.pdf",
        "categories": WHEEL_CATEGORIES,
        "mapping_type": "literature_vocabulary_alignment",
        "sample_aroma_prediction": False,
        "compounds": results
    }

    with open(
        OUTPUT_PATH,
        "w",
        encoding="utf-8"
    ) as f:
        json.dump(
            output,
            f,
            indent=2,
            ensure_ascii=False
        )

    mapped = sum(
        bool(item["wheel_categories"])
        for item in results
    )

    unmapped = len(results) - mapped

    print("=== TEA AROMA WHEEL MAPPING ===")
    print("Total senyawa:", len(results))
    print("Sudah dipetakan:", mapped)
    print("Belum dipetakan:", unmapped)

    print("\n=== HASIL PEMETAAN ===")

    for item in results:
        print(
            item["compound_name"],
            "->",
            item["wheel_categories"]
        )

    print("\nOutput:", OUTPUT_PATH)
    print("STATUS: AROMA WHEEL MAPPING BERHASIL!")


if __name__ == "__main__":
    main()
