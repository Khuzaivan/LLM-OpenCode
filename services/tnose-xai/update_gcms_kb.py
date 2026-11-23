
# ==========================================
# STEP 51 - INTEGRASI REFERENSI GC-MS
# T-Nose Aroma Knowledge Base
# ==========================================

import json
import shutil
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
KB_PATH = BASE_DIR / "knowledge_base" / "aroma_compounds.json"

GCMS_REFERENCE = {
    "authors": "Huang et al.",
    "year": 2023,
    "title": (
        "Aroma Components Analysis and Origin "
        "Differentiation of Black Tea Based on "
        "ATD-GC-MS and E-Nose"
    ),
    "journal": "Horticulturae",
    "doi": "10.3390/horticulturae9080885",
    "pages": [1, 10],
    "method": "ATD-GC-MS",
    "tea_type": "Fuyun 6 black tea",
    "study_scope": (
        "Sampel teh hitam dari tiga wilayah di China; "
        "bukan sampel Gambung T-Nose."
    )
}

# Senyawa yang sudah ada di KB dan juga
# dilaporkan dalam penelitian Huang et al.
EXISTING_COMPOUNDS = [
    "Linalool",
    "Hexanal"
]

# Empat senyawa tambahan dari penelitian GC-MS.
# Deskriptor dikosongkan sementara karena
# belum diverifikasi dari sumber odor descriptor.
NEW_COMPOUNDS = [
    {
        "compound_id": "CMP012",
        "compound_name": "Benzyl alcohol",
        "compound_family": "Aromatic alcohol"
    },
    {
        "compound_id": "CMP013",
        "compound_name": "Octanal",
        "compound_family": "Aldehyde"
    },
    {
        "compound_id": "CMP014",
        "compound_name": "Nonanal",
        "compound_family": "Aldehyde"
    },
    {
        "compound_id": "CMP015",
        "compound_name": "Decanal",
        "compound_family": "Aldehyde"
    }
]


def main():
    if not KB_PATH.exists():
        raise FileNotFoundError(KB_PATH)

    # Cadangan sebelum perubahan STEP 51
    backup = KB_PATH.with_name(
        "aroma_compounds_before_gcms.json.bak"
    )

    if not backup.exists():
        shutil.copy2(KB_PATH, backup)

    with open(KB_PATH, encoding="utf-8") as f:
        kb = json.load(f)

    compounds = kb["compounds"]

    by_name = {
        c["compound_name"].casefold(): c
        for c in compounds
    }

    by_id = {
        c["compound_id"]: c
        for c in compounds
    }

    updated = 0
    added = 0

    # Tambahkan referensi GC-MS ke senyawa lama
    for name in EXISTING_COMPOUNDS:
        compound = by_name.get(name.casefold())

        if compound is None:
            raise ValueError(
                f"Senyawa lama tidak ditemukan: {name}"
            )

        references = compound.setdefault(
            "references", []
        )

        already_exists = any(
            ref.get("doi") == GCMS_REFERENCE["doi"]
            for ref in references
        )

        if not already_exists:
            references.append(GCMS_REFERENCE.copy())
            updated += 1
            print(f"[UPDATED] {name}")
        else:
            print(f"[SKIP] Referensi sudah ada: {name}")

    # Tambahkan senyawa baru
    for item in NEW_COMPOUNDS:
        name = item["compound_name"]
        compound_id = item["compound_id"]

        if name.casefold() in by_name:
            print(f"[SKIP] Senyawa sudah ada: {name}")
            continue

        if compound_id in by_id:
            raise ValueError(
                f"ID {compound_id} sudah dipakai "
                "oleh senyawa lain."
            )

        compound = {
            **item,
            "aroma_descriptors": [],
            "tea_wheel_category": None,
            "evidence_type": "Literature association",
            "sample_compound_verified": False,
            "references": [GCMS_REFERENCE.copy()]
        }

        compounds.append(compound)
        by_name[name.casefold()] = compound
        by_id[compound_id] = compound

        added += 1
        print(f"[ADDED] {name}")

    kb["version"] = "1.2"

    ids = [c["compound_id"] for c in compounds]
    names = [
        c["compound_name"].casefold()
        for c in compounds
    ]

    assert len(ids) == len(set(ids))
    assert len(names) == len(set(names))
    assert len(compounds) == 15, (
        f"Target 15 senyawa, ditemukan {len(compounds)}"
    )

    # Semua senyawa harus memiliki referensi
    assert all(
        c.get("references")
        for c in compounds
    )

    with open(KB_PATH, "w", encoding="utf-8") as f:
        json.dump(
            kb,
            f,
            indent=2,
            ensure_ascii=False
        )

    print("\n=== HASIL UPDATE GC-MS ===")
    print("Referensi baru pada senyawa lama:", updated)
    print("Senyawa baru:", added)
    print("Total senyawa:", len(compounds))
    print("Referensi: Huang et al. (2023)")
    print("Metode: ATD-GC-MS")
    print("Status: KNOWLEDGE BASE GC-MS VALID!")


if __name__ == "__main__":
    main()
