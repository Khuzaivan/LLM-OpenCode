"""Agregasi profil kandidat aroma per kode teh berdasarkan beberapa pembacaan E-Nose.

Hanya membaca Excel, memanggil FastAPI /explain, dan menyimpan hasil lokal.
Skor/voting adalah dukungan heuristik, BUKAN akurasi/probabilitas aroma.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
SERVICE = ROOT / "services" / "tnose-xai"
sys.path.insert(0, str(ROOT))
from uji_konsistensi_aroma import read_data, predict  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description="Profil kandidat aroma agregat per kode teh")
    parser.add_argument("--excel", default=str(SERVICE / "data" / "Dataset e-nose 10 gas sensors (1).xlsx"))
    parser.add_argument("--codes", nargs="+", default=["GM 651", "GM 659", "GM 646", "GM 680"])
    parser.add_argument("--per-code", type=int, default=10, help="Jumlah pembacaan per kode, maksimum 60 biasanya")
    parser.add_argument("--endpoint", default="http://127.0.0.1:5007/explain")
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--output", default="profil_aroma_agregat")
    args = parser.parse_args()
    if args.per_code < 1:
        parser.error("--per-code minimal 1")
    df = read_data(Path(args.excel))
    details, profiles = [], []
    for code in args.codes:
        code = code.strip().upper()
        subset = df[df["kode_norm"] == code]
        if subset.empty:
            print(f"[WARN] Tidak ada sampel untuk {code}", flush=True)
            continue
        take = min(args.per_code, len(subset))
        positions = sorted(set(round(i * (len(subset) - 1) / max(1, take - 1)) for i in range(take)))
        category_votes, descriptor_votes, sensor_votes, rf_votes = Counter(), Counter(), Counter(), Counter()
        category_scores = defaultdict(list)
        failed = 0
        for count, position in enumerate(positions, 1):
            item = subset.iloc[position]
            record = {"kode_teh": code, "row_main": int(item.name), "label_dataset": str(item["Kategori"])}
            try:
                xai, aroma = predict(item, args.endpoint, args.timeout)
                cats = aroma.get("candidate_categories") or []
                desc = aroma.get("primary_category_descriptors") or []
                sensors = aroma.get("dominant_sensors") or []
                if not desc:
                    main_id = cats[0]["id"] if cats else None
                    desc = [d for d in aroma.get("candidate_descriptors_not_identified", []) if d.get("category_id") == main_id]
                if not cats:
                    raise ValueError("Tidak ada kandidat kategori (periksa SHAP/taxonomy)")
                cat = str(cats[0]["category"])
                descriptor = str(desc[0]["descriptor"]) if desc else ""
                score = float(cats[0]["heuristic_support"])
                rf = str(xai.get("predicted_category", ""))
                sensor_names = [s["sensor"] for s in sensors[:3]]
                category_votes[cat] += 1
                if descriptor:
                    descriptor_votes[(cat, descriptor)] += 1
                sensor_votes.update(sensor_names)
                rf_votes[rf] += 1
                category_scores[cat].append(score)
                record.update({"prediksi_rf": rf, "aroma_top1": cat, "deskriptor_top1": descriptor,
                               "skor_aturan": score, "sensor_dominan": ", ".join(sensor_names), "error": ""})
            except Exception as exc:
                failed += 1
                record.update({"prediksi_rf": "", "aroma_top1": "", "deskriptor_top1": "",
                               "skor_aturan": None, "sensor_dominan": "", "error": str(exc)})
            details.append(record)
            print(f"[{code} {count}/{len(positions)}] {record['aroma_top1'] or 'ERROR'} | {record['deskriptor_top1'] or record['error']}", flush=True)
        success = sum(category_votes.values())
        top_cat, top_votes = category_votes.most_common(1)[0] if success else (None, 0)
        desc_for_main = [(d, n) for (c, d), n in descriptor_votes.items() if c == top_cat]
        desc_for_main.sort(key=lambda x: (-x[1], x[0]))
        profile = {
            "kode_teh": code,
            "jumlah_pembacaan": len(positions), "berhasil": success, "gagal": failed,
            "prediksi_rf_counts": dict(rf_votes),
            "kategori_utama_agregat": top_cat,
            "frekuensi_top1": top_votes,
            "proporsi_kemunculan_top1": round(top_votes / success, 4) if success else None,
            "rata_rata_skor_aturan_kategori_utama": round(sum(category_scores[top_cat]) / top_votes, 4) if top_cat else None,
            "distribusi_kandidat": dict(category_votes),
            "deskriptor_utama_sekategori": [{"nama": d, "jumlah": n} for d, n in desc_for_main[:5]],
            "sensor_sering_dominan": [{"sensor": s, "jumlah_top3": n} for s, n in sensor_votes.most_common(5)],
            "aroma_verified": False,
            "peringatan": "Ini profil KANDIDAT berdasar voting aturan SHAP-taxonomy, bukan kepastian aroma, akurasi, atau probabilitas aroma.",
        }
        profiles.append(profile)
        print(f"=> {code}: {top_cat or 'BELUM ADA'} ({top_votes}/{success} valid) | descriptor: {desc_for_main[0][0] if desc_for_main else '-'}\n", flush=True)
    if not details:
        raise SystemExit("Tidak ada kode teh diproses")
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    df_out = pd.DataFrame(details)
    df_out.to_csv(str(out) + "_detail.csv", index=False, encoding="utf-8-sig")
    (Path(str(out) + "_ringkasan.json")).write_text(json.dumps(profiles, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n=== RINGKASAN PROFIL KANDIDAT ===")
    for p in profiles:
        print(f"{p['kode_teh']}: {p['kategori_utama_agregat']} | {p['frekuensi_top1']}/{p['berhasil']} | "
              f"deskriptor: {p['deskriptor_utama_sekategori'][0]['nama'] if p['deskriptor_utama_sekategori'] else '-'}")
    print(f"File: {out}_detail.csv dan {out}_ringkasan.json")


if __name__ == "__main__":
    main()
