"""Eksplorasi profil aroma dari kontribusi SHAP + taxonomy (BUKAN model aroma tervalidasi).

Input: JSON response /explain (atau dict XAIService.explain_reading()).
Taxonomy: wheel_taxonomy.json dari project, yang memuat mapping sensor->descriptor
sebagai HIPOTESIS kerja (tidak merupakan ground truth eksperimen).
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

TAXONOMY_DEFAULT = Path(__file__).with_name("wheel_taxonomy.json")


def _sensor_name(v: str) -> str:
    return "".join(ch for ch in str(v).upper() if ch.isalnum())


def _extract_contributions(payload: dict[str, Any]) -> list[dict[str, Any]]:
    contrib = payload.get("sensor_contributions")
    if not isinstance(contrib, list):
        contrib = (payload.get("methods") or {}).get("shap", {}).get("features", [])
    if not isinstance(contrib, list):
        raise ValueError("sensor_contributions / methods.shap.features harus berupa list")
    cleaned = []
    for item in contrib:
        if not isinstance(item, dict):
            continue
        sensor = _sensor_name(item.get("sensor", ""))
        score = item.get("shap_value", item.get("contribution"))
        try:
            score = float(score)
        except (ValueError, TypeError):
            continue
        if sensor and math.isfinite(score):
            cleaned.append({"sensor": sensor, "contribution": score})
    if not cleaned:
        raise ValueError("Tidak ada kontribusi SHAP sensor yang valid")
    return cleaned


def infer_aroma(payload: dict[str, Any], taxonomy_path: str | Path = TAXONOMY_DEFAULT,
                top_categories: int = 3, max_descriptors: int = 4) -> dict[str, Any]:
    """Skor dukungan heuristik sensor untuk kelompok aroma, bukan probabilitas aroma."""
    wheel = json.loads(Path(taxonomy_path).read_text(encoding="utf-8"))
    categories = wheel["categories"]
    subcats = {s["id"]: s for s in wheel["subcategories"]}
    descriptors = wheel["descriptors"]
    inputs = _extract_contributions(payload)
    # Positif SHAP hanya menerangkan kenaikan probabilitas KELAS RF yang diprediksi.
    positive = {entry["sensor"]: max(0.0, entry["contribution"]) for entry in inputs}
    total_positive = sum(positive.values())
    if total_positive <= 1e-12:
        return {
            "status": "insufficient_signal", "method": "shap_taxonomy_heuristic_v1",
            "predicted_category_rf": payload.get("predicted_category"),
            "message": "Tidak ada kontribusi SHAP positif; estimasi aroma tidak dibuat.",
            "aroma_verified": False,
        }
    shares = {k: v / total_positive for k, v in positive.items()}
    # Ranked dominant signals WITHOUT declaring any chemical compound detection.
    dominant = [
        {"sensor": entry["sensor"], "shap_contribution": round(entry["contribution"], 6),
         "positive_contribution_share": round(shares.get(entry["sensor"], 0.0), 4)}
        for entry in sorted(inputs, key=lambda x: max(x["contribution"], 0), reverse=True)
        if entry["contribution"] > 0
    ]

    def support(sensor_list: list[str]) -> tuple[float, list[str]]:
        names = {_sensor_name(n) for n in sensor_list}
        hits = [name for name in names if shares.get(name, 0.0) > 0]
        # Fraction of positive SHAP assigned to referenced sensors.
        return sum(shares.get(name, 0.0) for name in names), sorted(hits, key=lambda n: -shares[n])

    ranked_categories = []
    for c in categories:
        value, hits = support(c.get("typical_sensors", []))
        if value > 0:
            ranked_categories.append({
                "id": c["id"], "category": c["label"],
                "category_id_label": c.get("label_id", ""),
                "heuristic_support": round(value, 4), "supporting_sensors": hits,
            })
    ranked_categories.sort(key=lambda x: (-x["heuristic_support"], x["category"]))
    top = ranked_categories[:max(1, top_categories)]

    # Descriptor suggestions are NEVER sorted as independently validated labels.
    # Same combinations of sensor can't disambiguate Jasmine vs another floral note.
    choices = []
    chosen_ids = {c["id"] for c in top}
    for d in descriptors:
        if d.get("category") not in chosen_ids:
            continue
        strength, hits = support(d.get("sensors", []))
        if strength > 0:
            sub = subcats.get(d.get("subcategory", ""), {})
            choices.append({
                "descriptor": d["label"], "category_id": d["category"],
                "subcategory": sub.get("label"),
                "heuristic_support": round(strength, 4),
                "supporting_sensors": hits,
                "mapping_status": "unvalidated_sensor_to_aroma_hypothesis",
            })
    # Prioritaskan deskriptor dari kategori aroma peringkat pertama.
    # Versi lama mengurutkan SEMUA deskriptor berdasarkan skor global;
    # akibatnya 'FRUIT' bisa tampil dengan deskriptor 'ROASTED NUTS'.
    category_rank = {c["id"]: idx for idx, c in enumerate(top)}
    choices.sort(key=lambda x: (
        category_rank.get(x["category_id"], len(top)),
        -x["heuristic_support"],
        x["descriptor"],
    ))
    shown = choices[:max(1, max_descriptors)]
    # Penyajian ringkas peringkat pertama, bebas dari kategori pendamping.
    primary_id = top[0]["id"] if top else None
    primary_descriptors = [d for d in choices if d["category_id"] == primary_id][:max(1, max_descriptors)]

    leading = top[0] if top else None
    sensor_words = ", ".join((leading or {}).get("supporting_sensors", [])) or "tidak ada"
    reason = (
        f"SHAP positif terbesar untuk prediksi kategori RF berasal dari sensor: "
        f"{', '.join(d['sensor'] for d in dominant[:3])}. "
        f"Aturan sementara taxonomy mengaitkan sensor {sensor_words} dengan kelompok "
        f"{leading['category'] if leading else 'yang belum terpetakan'}. "
        "Ini adalah kandidat profil aroma menurut aturan eksploratif, bukan hasil deteksi "
        "senyawa atau prediksi aroma tervalidasi. SHAP menerangkan kategori model A-F, "
        "bukan memvalidasi aroma tertentu."
    )
    return {
        "status": "heuristic_only", "method": "shap_taxonomy_heuristic_v1_1",
        "predicted_category_rf": payload.get("predicted_category"),
        "aroma_verified": False,
        "dominant_sensors": dominant[:5],
        "candidate_categories": top,
        "candidate_descriptors_not_identified": shown,
        "primary_category_descriptors": primary_descriptors,
        "interpretation": reason,
        "limitations": [
            "Belum tersedia label aroma untuk melatih/menguji prediksi spesifik.",
            "Mapping sensor dalam taxonomy adalah hipotesis, tidak otomatis hubungan kausal.",
            "Sensor MOS memiliki cross-sensitivity; beberapa deskriptor tidak bisa dipisahkan oleh aturan ini.",
            "heuristic_support bukan probabilitas aroma, confidence, atau kadar senyawa.",
            "Pengukuran sensor harus menggunakan prosedur baseline dan kalibrasi konsisten.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Prototipe kandidat aroma dari SHAP dan wheel taxonomy")
    parser.add_argument("--explain", required=True, help="JSON hasil POST /explain")
    parser.add_argument("--taxonomy", default=str(TAXONOMY_DEFAULT), help="wheel_taxonomy.json")
    args = parser.parse_args()
    payload = json.loads(Path(args.explain).read_text(encoding="utf-8-sig"))
    print(json.dumps(infer_aroma(payload, args.taxonomy), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
