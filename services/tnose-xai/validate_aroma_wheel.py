# ==========================================
# STEP 53 - VALIDASI TEA AROMA WHEEL
# T-Nose Scientific Knowledge Base
# ==========================================

import json
import shutil
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
KB_DIR = BASE_DIR / "knowledge_base"

AROMA_PATH = KB_DIR / "aroma_compounds.json"
WHEEL_PATH = KB_DIR / "aroma_wheel_mapping.json"

# Pemetaan kategori yang lebih konservatif.
# Ini bukan prediksi aroma sampel.
#
# Kategori di sini adalah kategori luas.
# Deskriptor yang belum memiliki padanan
# yang jelas tidak dipaksakan ke kategori lain.

REVIEWED_MAPPING = {
    "Linalool": ["Floral"],
    "Geraniol": ["Floral"],
    "(Z)-Jasmone": ["Floral"],
    "Linalool oxide": ["Floral"],
    "Beta-ionone": ["Floral"],

    "Hexanal": ["Plants/Herbaceous"],
    "Limonene": ["Fruit"],
    "2-Methylbutanal": ["Nutty"],
    "1-Hexanol": [
        "Plants/Herbaceous",
        "Fruit"
    ],
    "2,3-Pentanedione": [
        "Nutty",
        "Sweet"
    ],
    "Benzaldehyde": [
        "Nutty",
        "Sweet"
    ],

    # Belum ada deskriptor yang disimpan
    # dan diverifikasi dalam KB.
    "Benzyl alcohol": [],
    "Octanal": [],
    "Nonanal": [],
    "Decanal": []
}


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def main():

    aroma_kb = load_json(AROMA_PATH)
    wheel_kb = load_json(WHEEL_PATH)

    compounds = aroma_kb["compounds"]
    mappings = wheel_kb["compounds"]

    aroma_index = {
        c["compound_name"]: c
        for c in compounds
    }

    allowed_categories = set(
        wheel_kb["categories"]
    )

    assert len(compounds) == 15
    assert len(mappings) == 15

    assert set(aroma_index) == set(
        REVIEWED_MAPPING
    )

    mapping_names = [
        item["compound_name"]
        for item in mappings
    ]

    assert len(mapping_names) == len(
        set(mapping_names)
    )

    assert set(mapping_names) == set(
        aroma_index
    )

    print("=== VALIDASI AROMA WHEEL ===")

    changes = 0

    for item in mappings:

        name = item["compound_name"]
        source = aroma_index[name]

        new_categories = REVIEWED_MAPPING[name]
        old_categories = item["wheel_categories"]

        # Kategori harus terdapat dalam wheel
        assert all(
            category in allowed_categories
            for category in new_categories
        )

        # Tidak boleh dipetakan kalau
        # deskriptor ilmiahnya kosong.
        descriptors = source.get(
            "aroma_descriptors", []
        )

        if not descriptors:
            assert not new_categories, (
                f"{name} belum memiliki deskriptor."
            )

        if old_categories != new_categories:
            changes += 1
            print(
                f"[REVIEW] {name}: "
                f"{old_categories} -> {new_categories}"
            )

        item["wheel_categories"] = new_categories

        item["mapping_status"] = (
            "mapped_from_literature_descriptors"
            if new_categories
            else "unmapped_insufficient_descriptors"
        )

        item["compound_verified_in_tnose_sample"] = False

    # Simpan cadangan sebelum perubahan.
    backup_path = WHEEL_PATH.with_name(
        "aroma_wheel_mapping_before_review.json.bak"
    )

    if not backup_path.exists():
        shutil.copy2(
            WHEEL_PATH,
            backup_path
        )

    wheel_kb["version"] = "1.1"

    wheel_kb["mapping_type"] = (
        "conservative_literature_vocabulary_alignment"
    )

    wheel_kb["sample_aroma_prediction"] = False

    wheel_kb["review_note"] = (
        "Kategori aroma merupakan pemetaan "
        "kosakata literatur, bukan bukti "
        "keberadaan senyawa atau prediksi "
        "aroma sampel T-Nose."
    )

    with open(
        WHEEL_PATH,
        "w",
        encoding="utf-8"
    ) as f:
        json.dump(
            wheel_kb,
            f,
            ensure_ascii=False,
            indent=2
        )

    # Baca ulang file hasil perubahan
    verified = load_json(WHEEL_PATH)

    mapped = sum(
        bool(item["wheel_categories"])
        for item in verified["compounds"]
    )

    unmapped = (
        len(verified["compounds"]) - mapped
    )

    assert mapped == 11
    assert unmapped == 4

    print("\n=== HASIL VALIDASI ===")
    print("Total senyawa:", len(compounds))
    print("Senyawa terpetakan:", mapped)
    print("Belum terpetakan:", unmapped)
    print("Pemetaan direvisi:", changes)
    print("Prediksi aroma sampel: TIDAK")

    print(
        "\nSTATUS: AROMA WHEEL BERHASIL DIVALIDASI!"
    )


if __name__ == "__main__":
    main()
