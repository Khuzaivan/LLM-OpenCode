"""Endpoint profil aroma eksploratif (SHAP -> taxonomy) per kode teh.

Bukan identifikasi senyawa/aroma dan tidak memiliki ground-truth aroma.
Model RF dipakai hanya untuk kategori A/C/D/E/F. Tidak menulis ke dataset.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
import math

import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from aroma_hypothesis import infer_aroma

router = APIRouter(prefix="/api/aroma", tags=["Aroma Profile (experimental)"])
BASE = Path(__file__).resolve().parent
DATASET = BASE / "data" / "Dataset e-nose 10 gas sensors (1).xlsx"
TAXONOMY = BASE / "wheel_taxonomy.json"
SENSORS = ("MQ6", "MQ4", "TGS2620", "MQ5", "MQ2", "TGS2602", "MQ7", "MQ3", "MQ135", "MQ138")


def _get_xai():
    # Resolve pada waktu request agar kompatibel dengan api.py versi service() / get_xai().
    import api
    for name in ("service", "get_xai"):
        getter = getattr(api, name, None)
        if callable(getter):
            model = getter()
            if hasattr(model, "explain_reading"):
                return model
    for name in ("_service", "_xai"):
        model = getattr(api, name, None)
        if model is not None and hasattr(model, "explain_reading"):
            return model
    raise HTTPException(status_code=503, detail="XAIService FastAPI belum siap")


@lru_cache(maxsize=2)
def _load_dataset(mtime_ns: int):
    if not DATASET.is_file():
        raise FileNotFoundError(f"Dataset tidak ditemukan: {DATASET}")
    preview = pd.read_excel(DATASET, sheet_name="Main", header=None, nrows=10)
    header = next((int(i) for i, row in preview.iterrows()
                   if "Kode Teh" in row.values and "Kategori" in row.values), None)
    if header is None:
        raise ValueError("Header Kode Teh dan Kategori tidak ditemukan pada sheet Main")
    df = pd.read_excel(DATASET, sheet_name="Main", header=header)
    df.columns = df.columns.astype(str).str.strip()
    needed = ["Kode Teh", "Kategori", *SENSORS]
    missing = [x for x in needed if x not in df.columns]
    if missing:
        raise ValueError(f"Kolom dataset kurang: {missing}")
    df = df.dropna(subset=needed).copy()
    df["kode_norm"] = df["Kode Teh"].astype(str).str.strip().str.upper()
    return df


def _data():
    try:
        return _load_dataset(DATASET.stat().st_mtime_ns)
    except (OSError, ValueError, KeyError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/codes")
def aroma_codes():
    counts = _data().groupby("kode_norm", sort=True).size()
    return {"codes": [{"code": code, "readings": int(n)} for code, n in counts.items()],
            "total_codes": len(counts), "aroma_verified": False}


@lru_cache(maxsize=80)
def _aggregate(code: str, limit: int, dataset_stamp: int, taxonomy_stamp: int):
    df = _load_dataset(dataset_stamp)
    sample = df[df["kode_norm"] == code]
    if sample.empty:
        raise HTTPException(status_code=404, detail=f"Kode teh tidak ada: {code}")
    n = min(limit, len(sample))
    # Merata pada seluruh urutan 60 pembacaan, bukan 10 baris berurutan.
    positions = sorted({round(i * (len(sample) - 1) / max(1, n - 1)) for i in range(n)})
    rf_votes, category_votes, descriptor_votes, sensor_votes = Counter(), Counter(), Counter(), Counter()
    scores = defaultdict(list)
    failures = []
    xai = _get_xai()
    for pos in positions:
        row = sample.iloc[pos]
        values = {s: float(row[s]) for s in SENSORS}
        try:
            if not all(math.isfinite(v) for v in values.values()):
                raise ValueError("Nilai sensor tidak finite")
            result = xai.explain_reading(values)
            aroma = infer_aroma(result, taxonomy_path=TAXONOMY)
            categories = aroma.get("candidate_categories") or []
            if not categories:
                raise ValueError("Tidak ada kandidat kategori dari mapping sensor")
            main = categories[0]
            cat_name = main["category"]
            category_votes[cat_name] += 1
            scores[cat_name].append(float(main["heuristic_support"]))
            rf_votes[str(result["predicted_category"])] += 1
            for feat in (aroma.get("dominant_sensors") or [])[:3]:
                sensor_votes[feat["sensor"]] += 1
            primary_desc = aroma.get("primary_category_descriptors") or []
            if not primary_desc:
                primary_desc = [d for d in aroma.get("candidate_descriptors_not_identified", [])
                                if d.get("category_id") == main["id"]]
            if primary_desc:
                descriptor_votes[(cat_name, primary_desc[0]["descriptor"])] += 1
        except (ValueError, TypeError, KeyError, IndexError, OSError) as exc:
            failures.append({"row_index": int(row.name), "reason": str(exc)[:180]})

    success = sum(category_votes.values())
    if not success:
        raise HTTPException(status_code=422, detail="Tidak ada pembacaan menghasilkan kandidat aroma")
    ordered = sorted(category_votes.items(), key=lambda x: (-x[1], x[0]))
    primary, count = ordered[0]
    main_descriptors = sorted(
        ((desc, qty) for (category, desc), qty in descriptor_votes.items() if category == primary),
        key=lambda x: (-x[1], x[0]),
    )
    dominant = sensor_votes.most_common(5)
    label_votes = rf_votes.most_common()
    explanation = (
        f"Dari {success} pembacaan sensor {code}, kandidat kategori {primary} muncul {count} kali "
        f"({count / success:.1%}). Sensor yang paling sering masuk tiga kontribusi SHAP positif "
        f"adalah {', '.join(s for s, _ in dominant[:3])}. "
        "SHAP menjelaskan keputusan Random Forest pada kategori A-F; asosiasi sensor ke aroma "
        "berasal dari mapping eksploratif Tea Aroma Wheel, bukan bukti deteksi aroma tertentu."
    )
    return {
        "status": "ok", "method": "aggregate_shap_taxonomy_heuristic_v1_1",
        "kode_teh": code, "jumlah_pembacaan": len(positions), "berhasil": success,
        "gagal": len(failures), "prediksi_rf_counts": dict(label_votes),
        "kategori_utama_agregat": primary, "frekuensi_top1": count,
        "proporsi_kemunculan_top1": round(count / success, 4),
        "rata_rata_skor_aturan_kategori_utama": round(sum(scores[primary]) / count, 4),
        "distribusi_kandidat": dict(category_votes),
        "kategori_alternatif": [
            {"nama": name, "jumlah": qty, "proporsi": round(qty / success, 4)}
            for name, qty in ordered[1:]
        ],
        "deskriptor_utama_sekategori": [
            {"nama": name, "jumlah": qty} for name, qty in main_descriptors[:5]
        ],
        "sensor_sering_dominan": [
            {"sensor": name, "jumlah_top3": qty} for name, qty in dominant
        ],
        "penjelasan": explanation,
        "aroma_verified": False,
        "peringatan": "KANDIDAT aroma menurut aturan SHAP-taxonomy; frekuensi bukan akurasi/probabilitas aroma.",
        "limitations": [
            "Tanpa label panelis/GC-MS per sampel, identitas aroma belum dapat diverifikasi.",
            "Sensor MOS memiliki cross-sensitivity; aroma berbeda dapat memiliki dukungan sensor sama.",
            "Dominansi SHAP bersifat relatif terhadap prediksi kelas RF, bukan identifikasi senyawa.",
        ],
        "errors_preview": failures[:3],
    }


@router.get("/profile/{code}")
def aroma_profile(code: str, per_code: int = Query(default=60, ge=1, le=60)):
    normal = " ".join(code.upper().strip().split())
    if not normal or len(normal) > 60:
        raise HTTPException(status_code=422, detail="Kode teh tidak valid")
    df = _data()
    if normal not in set(df["kode_norm"].unique()):
        raise HTTPException(status_code=404, detail=f"Kode teh tidak ada: {normal}")
    if not TAXONOMY.exists():
        raise HTTPException(status_code=503, detail="wheel_taxonomy.json tidak ditemukan")
    return _aggregate(normal, per_code, DATASET.stat().st_mtime_ns, TAXONOMY.stat().st_mtime_ns)
