
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent.parent

EXCEL_PATH = (
    PROJECT_DIR / "Dataset e-nose 10 gas sensors (1).xlsx"
)

KEYWORDS = [
    "aroma",
    "bau",
    "odor",
    "floral",
    "fruity",
    "grassy",
    "nutty",
    "sweet",
    "panelis",
    "sensory",
    "deskripsi",
    "volatile",
    "gc-ms"
]


def main():
    print("=== AUDIT DATA LABEL AROMA ===")

    xls = pd.ExcelFile(EXCEL_PATH)

    print("\nDaftar sheet:")
    for sheet in xls.sheet_names:
        print("-", sheet)

    for sheet in xls.sheet_names:

        df = pd.read_excel(
            EXCEL_PATH,
            sheet_name=sheet,
            header=None
        )

        print("\n" + "=" * 50)
        print("SHEET:", sheet)
        print("Jumlah baris:", len(df))
        print("Jumlah kolom:", len(df.columns))

        print("\nPreview 5 baris pertama:")
        print(
            df.head(5).to_string(
                index=False,
                header=False
            )
        )

        print("\nPencarian kata kunci aroma:")

        matches = []

        # Cari pada semua sel, termasuk header
        for row_idx, row in df.iterrows():
            for col_idx, value in row.items():

                text = str(value).lower()

                if any(
                    keyword in text
                    for keyword in KEYWORDS
                ):
                    matches.append({
                        "row": row_idx + 1,
                        "column": col_idx + 1,
                        "value": str(value)[:120]
                    })

        if matches:
            for match in matches[:30]:
                print(
                    f"Baris {match['row']}, "
                    f"Kolom {match['column']}: "
                    f"{match['value']}"
                )
        else:
            print(
                "Tidak ada kata kunci aroma ditemukan."
            )

    print("\nSTATUS: AUDIT LABEL AROMA SELESAI!")


if __name__ == "__main__":
    main()
