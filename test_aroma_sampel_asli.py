"""Uji E-Nose asli -> FastAPI /explain -> SHAP -> kandidat Tea Aroma Wheel.

Hanya membaca Excel dan melakukan POST ke FastAPI; tidak mengubah model/data.
Contoh:
 python test_aroma_sampel_asli.py --excel 'services/tnose-xai/data/Dataset e-nose 10 gas sensors (1).xlsx' --row 0
"""
import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

import pandas as pd

SENSORS = ["MQ6", "MQ4", "TGS2620", "MQ5", "MQ2", "TGS2602", "MQ7", "MQ3", "MQ135", "MQ138"]


def read_main(path: Path) -> pd.DataFrame:
    preview = pd.read_excel(path, sheet_name="Main", header=None, nrows=8)
    header_row = None
    for i in range(len(preview)):
        items = [str(v).strip() for v in preview.iloc[i].tolist()]
        if "Kode Teh" in items and "Kategori" in items and all(s in items for s in SENSORS):
            header_row = i
            break
    if header_row is None:
        raise ValueError("Header sheet Main tidak ditemukan pada delapan baris pertama")
    df = pd.read_excel(path, sheet_name="Main", header=header_row)
    df.columns = [str(c).strip() for c in df.columns]
    return df.dropna(subset=SENSORS, how="any").reset_index(drop=True)


def main():
    parser = argparse.ArgumentParser(description="Uji kandidat aroma dari pembacaan sensor asli")
    parser.add_argument("--excel", required=True, type=Path)
    parser.add_argument("--row", type=int, default=0, help="Index pembacaan, mulai 0")
    parser.add_argument("--endpoint", default="http://127.0.0.1:5007/explain")
    parser.add_argument("--save", type=Path, default=Path("hasil_aroma_sampel_asli.json"))
    args = parser.parse_args()
    if not args.excel.is_file():
        parser.error(f"Excel tidak ditemukan: {args.excel}")
    df = read_main(args.excel)
    if not 0 <= args.row < len(df):
        parser.error(f"--row harus 0 sampai {len(df)-1}")
    item = df.iloc[args.row]
    sensors = {key: float(item[key]) for key in SENSORS}
    request_data = json.dumps({"sensors": sensors, "top": 10, "methods": ["shap"]}).encode("utf-8")
    req = urllib.request.Request(
        args.endpoint,
        data=request_data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            xai = json.load(resp)
    except urllib.error.HTTPError as exc:
        print(f"FastAPI HTTP {exc.code}: {exc.read().decode('utf-8', errors='replace')}", file=sys.stderr)
        sys.exit(1)
    except urllib.error.URLError as exc:
        print(f"Tidak bisa terhubung ke FastAPI: {exc}. Pastikan server port 5007 menyala.", file=sys.stderr)
        sys.exit(1)

    script_dir = Path(__file__).resolve().parent
    service_dir = script_dir / "services" / "tnose-xai"
    if not service_dir.is_dir():
        raise FileNotFoundError(f"Folder service tidak ditemukan: {service_dir}")
    sys.path.insert(0, str(service_dir))
    from aroma_hypothesis import infer_aroma

    aroma = infer_aroma(xai, taxonomy_path=service_dir / "wheel_taxonomy.json")
    output = {
        "source": "real_excel_sensor_reading",
        "excel_sheet": "Main",
        "reading_index_zero_based": args.row,
        "tea_code": str(item.get("Kode Teh", "")),
        "dataset_category_label": str(item.get("Kategori", "")),
        "sensors": sensors,
        "model_xai": xai,
        "aroma_hypothesis": aroma,
    }
    args.save.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Kode teh                : {output['tea_code']}")
    print(f"Label kategori dataset  : {output['dataset_category_label']}")
    print(f"Prediksi Random Forest  : {xai.get('predicted_category')}")
    print("Sensor dominan (SHAP+)  :", ", ".join(s["sensor"] for s in aroma.get("dominant_sensors", [])[:3]) or "tidak ada")
    print("Kategori aroma kandidat :", ", ".join(f"{c['category']} ({c['heuristic_support']:.4f})" for c in aroma.get("candidate_categories", [])) or "belum dapat ditentukan")
    print("Deskriptor kandidat     :", ", ".join(d["descriptor"] for d in aroma.get("candidate_descriptors_not_identified", [])) or "belum dapat ditentukan")
    print("Status                  : HIPOTESIS, BELUM TERVALIDASI")
    print(f"Detail JSON             : {args.save.resolve()}")


if __name__ == "__main__":
    main()
