
# ==========================================
# STEP 50 - UPDATE AROMA KNOWLEDGE BASE
# T-Nose Scientific References
# ==========================================

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

KB_PATH = (
    BASE_DIR
    / "knowledge_base"
    / "aroma_compounds.json"
)

REFERENCE = {
    "authors": "Chen et al.",
    "year": 2022,
    "title": (
        "Aroma quality evaluation of Dianhong black tea "
        "infusions by the combination of rapid gas phase "
        "electronic nose and multivariate statistical analysis"
    ),
    "journal": "LWT - Food Science and Technology",
    "doi": "10.1016/j.lwt.2021.112496",
    "pages": [4, 5],
    "method": "Fast GC-E-Nose",
    "tea_type": "Dianhong black tea infusion"
}

NEW_COMPOUNDS = [
    {
        "compound_id": "CMP006",
        "compound_name": "Hexanal",
        "compound_family": "Aldehyde",
        "aroma_descriptors": [
            "Green",
            "Woody",
            "Fatty",
            "Grassy",
            "Citrus-like"
        ]
    },
    {
        "compound_id": "CMP007",
        "compound_name": "Limonene",
        "compound_family": "Monoterpene",
        "aroma_descriptors": [
            "Lemon-like"
        ]
    },
    {
        "compound_id": "CMP008",
        "compound_name": "2-Methylbutanal",
        "compound_family": "Aldehyde",
        "aroma_descriptors": [
            "Chocolate-like",
            "Nutty-like",
            "Fermented",
            "Musty"
        ]
    },
    {
        "compound_id": "CMP009",
        "compound_name": "1-Hexanol",
        "compound_family": "Alcohol",
        "aroma_descriptors": [
            "Green",
            "Fruity"
        ]
    },
    {
        "compound_id": "CMP010",
        "compound_name": "2,3-Pentanedione",
        "compound_family": "Diketone",
        "aroma_descriptors": [
            "Buttery",
            "Nutty",
            "Toasted",
            "Caramellic"
        ]
    },
    {
        "compound_id": "CMP011",
        "compound_name": "Benzaldehyde",
        "compound_family": "Aldehyde",
        "aroma_descriptors": [
            "Sharp sweet",
            "Almond-like",
            "Woody"
        ]
    }
]


def main():

    if not KB_PATH.exists():
        raise FileNotFoundError(
            f"Knowledge Base tidak ditemukan: {KB_PATH}"
        )

    with open(KB_PATH, "r", encoding="utf-8") as f:
        kb = json.load(f)

    compounds = kb["compounds"]

    existing_ids = {
        item["compound_id"]
        for item in compounds
    }

    existing_names = {
        item["compound_name"].casefold()
        for item in compounds
    }

    added = 0

    for item in NEW_COMPOUNDS:

        compound_id = item["compound_id"]
        compound_name = item["compound_name"]

        if compound_id in existing_ids:
            print(f"[SKIP] ID sudah ada: {compound_id}")
            continue

        if compound_name.casefold() in existing_names:
            print(f"[SKIP] Senyawa sudah ada: {compound_name}")
            continue

        compound = {
            **item,
            # Ditunda sampai diperiksa langsung
            # dengan Tea Tasting Wheel
            "tea_wheel_category": None,
            "evidence_type": "Literature association",
            "sample_compound_verified": False,
            "references": [REFERENCE.copy()]
        }

        compounds.append(compound)

        existing_ids.add(compound_id)
        existing_names.add(compound_name.casefold())

        added += 1
        print(f"[ADDED] {compound_name}")

    kb["version"] = "1.1"

    # Backup sebelum menyimpan perubahan
    backup_path = KB_PATH.with_suffix(".json.bak")

    if not backup_path.exists():
        backup_path.write_text(
            KB_PATH.read_text(encoding="utf-8"),
            encoding="utf-8"
        )

    with open(KB_PATH, "w", encoding="utf-8") as f:
        json.dump(
            kb,
            f,
            indent=2,
            ensure_ascii=False
        )

    # Validasi isi setelah penyimpanan
    with open(KB_PATH, "r", encoding="utf-8") as f:
        verified = json.load(f)

    result_compounds = verified["compounds"]

    ids = [
        item["compound_id"]
        for item in result_compounds
    ]

    names = [
        item["compound_name"].casefold()
        for item in result_compounds
    ]

    assert len(ids) == len(set(ids))
    assert len(names) == len(set(names))
    assert len(result_compounds) == 11, (
        "Jumlah senyawa belum sesuai target 11."
    )

    print("\n================================")
    print("HASIL UPDATE AROMA KNOWLEDGE BASE")
    print("================================")
    print("Senyawa baru:", added)
    print("Total senyawa:", len(result_compounds))
    print("Referensi baru:", "Chen et al. (2022)")
    print("Status: KNOWLEDGE BASE BERHASIL DIPERBARUI!")


if __name__ == "__main__":
    main()
