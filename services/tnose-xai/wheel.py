"""Pencocokan term Tea Aroma Wheel dengan pola respons sensor T-Nose.

Modul ini menerjemahkan penjelasan XAI menjadi "term aroma" berlabel sesuai
struktur roda aroma teh (3 cincin):

    kategori (floral / fruity / green / woody / roasted / other)
        -> subkategori (melati, panggang, ...)
            -> deskriptor (melati, karamel, alkohol, ...)

Prinsip yang dipegang:

1. **Intensitas term ditentukan oleh z-score sensor, bukan oleh LLM.**
   Setiap deskriptor punya daftar sensor pendukung. z-score positive = aroma
   terindikasi hadir; z-score negatif = aroma terindikasi tidak hadir. Ini
   membuat prediksi bisa dihitung ulang dan diverifikasi secara manual.

2. **Bukti XAI dipakai sebagai penimbang, bukan sebagai sumber nilai.**
   Kontribusi SHAP/LIME hanya mengukur seberapa besar sensor memengaruhi
   prediksi *klaster*, bukan intensitas aroma. Jadi SHAP dipakai untuk
   (a) memberi arah keyakinan, dan (b) menyertakan bukti per sensor.

3. **Tidak ada klaim senyawa/ppm.** Sensor MOS tidak selektif, jadi setiap
   output membawa ``claim_limit`` dari taksonomi.

4. **Label mutunya satu sumber kebenaran.** Semua term wheel yang boleh muncul
   pada prompt Gemini diambil dari :func:`prompt_lexicon`, bukan disalin ulang
   di sisi PHP. Ini menutup celah sinkronisasi yang sebelumnya ada antara
   ``knowledge.py`` dan ``AromaNarrativeService::AROMA_SENSOR_MAP``.
"""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

import config


class WheelError(RuntimeError):
    pass


# --------------------------------------------------------------------------- #
# Pemuatan taksonomi
# --------------------------------------------------------------------------- #


@lru_cache(maxsize=1)
def taxonomy() -> dict[str, Any]:
    """Baca dan validasi wheel_taxonomy.json."""
    path = config.WHEEL_TAXONOMY_PATH
    if not path.exists():
        raise WheelError(f"Taksonomi roda aroma tidak ditemukan: {path}")

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise WheelError(f"Taksonomi roda aroma bukan JSON valid: {exc}") from exc

    for key in ("categories", "subcategories", "descriptors"):
        if not data.get(key):
            raise WheelError(f"Taksonomi roda aroma tidak punya key '{key}'")

    category_ids = {c["id"] for c in data["categories"]}
    subcategory_ids = {s["id"] for s in data["subcategories"]}

    for sub in data["subcategories"]:
        if sub["category"] not in category_ids:
            raise WheelError(
                f"Subkategori '{sub['id']}' menunjuk kategori '{sub['category']}' yang tidak ada."
            )

    known_sensors = set(config.SENSORS)
    for term in data["descriptors"]:
        unknown = [s for s in term.get("sensors", []) if s not in known_sensors]
        if unknown:
            raise WheelError(
                f"Deskriptor '{term['id']}' memakai sensor di luar config.SENSORS: {unknown}"
            )
        if term["category"] not in category_ids:
            raise WheelError(
                f"Deskriptor '{term['id']}' menunjuk kategori '{term['category']}' yang tidak ada."
            )
        if term["subcategory"] not in subcategory_ids:
            raise WheelError(
                f"Deskriptor '{term['id']}' menunjuk subkategori '{term['subcategory']}' yang tidak ada."
            )
        if not term.get("sensors"):
            raise WheelError(f"Deskriptor '{term['id']}' tidak punya sensor pendukung.")

    return data


def _index() -> dict[str, dict[str, Any]]:
    return {t["id"]: t for t in taxonomy()["descriptors"]}


def category_of(term_id: str) -> dict[str, Any] | None:
    index = {c["id"]: c for c in taxonomy()["categories"]}
    term = _index().get(term_id)
    return index.get(term["category"]) if term else None


def subcategory_of(term_id: str) -> dict[str, Any] | None:
    index = {s["id"]: s for s in taxonomy()["subcategories"]}
    term = _index().get(term_id)
    return index.get(term["subcategory"]) if term else None


# --------------------------------------------------------------------------- #
# Perhitungan intensitas
# --------------------------------------------------------------------------- #


def _contribution_index(explanation: dict[str, Any]) -> dict[str, float]:
    """Ambil peta sensor -> |kontribusi| dari SHAP, fallback ke LIME.

    Nilai absolut dipakai karena besarnya pengaruh sensor terhadap prediksi
    klaster tidak berkorelasi dengan arah aroma; arah sudah ditangani z-score.
    """
    methods = explanation.get("methods") or {}
    for key in ("shap", "breakdown", "lime"):
        features = (methods.get(key) or {}).get("features") or []
        if features:
            return {
                str(f["sensor"]): abs(float(f.get("contribution", f.get("weight", 0.0))))
                for f in features
                if f.get("sensor")
            }
    return {}


def _normalize_contributions(raw: dict[str, float]) -> dict[str, float]:
    peak = max(raw.values()) if raw else 0.0
    if peak <= 0:
        return {sensor: 0.0 for sensor in raw}
    return {sensor: value / peak for sensor, value in raw.items()}


def _intensity(
    z_scores: dict[str, float], sensors: list[str], saturation: float
) -> tuple[float, list[str], float, float]:
    """Hitung intensitas aroma sebuah deskriptor dari z-score sensor pendukung.

    Intensitas ditentukan sensor **puncak** (z tertinggi), bukan rata-rata seluruh
    sensor. Alasannya: rata-rata akan menghapus term yang hanya punya satu sensor
    relevan terangkat, padahal justru sensor itulah penanda aroma yang kuat.
    Rata-rata tetap dipakai sebagai *agreement* untuk mengukur seberapa konsisten
    sensor lain mendukung kesimpulan yang sama.

    Sensor dengan z-score negatif dihitung sebagai sensor yang **melawan**
    kesimpulan aroma, bukan diabaikan diam-diam; proporsinya dilaporkan
    sebagai ``coverage``.
    """
    values = [float(z_scores.get(sensor, 0.0)) for sensor in sensors]
    if not values:
        return 0.0, [], 0.0, 0.0

    positive = [v for v in values if v > 0]
    peak = max(values)

    # Sensor dianggap "mendukung" bila z >= 0.5 (ambang zona TINGGI/NORMAL).
    elevated = [s for s in sensors if float(z_scores.get(s, 0.0)) >= 0.5]

    intensity = min(1.0, max(0.0, peak) / saturation) if peak > 0 else 0.0
    agreement = (
        min(1.0, (sum(positive) / len(positive)) / saturation) if positive else 0.0
    )
    coverage = len(elevated) / len(sensors)
    return intensity, elevated, agreement, coverage


def _confidence_label(intensity: float, evidence: float, n_elevated: int, declared: str) -> str:
    """Naikkan keyakinan hanya bila bukti sensor dan XAI sama-sama menguat.

    ``declared`` adalah keyakinan taksonomi (batas atas yang bisa dicapai),
    sehingga term ber-confidence 'rendah' tidak akan pernah dilaporkan 'tinggi'
    hanya karena intensitasnya kebetulan besar.
    """
    ladder = ["rendah", "sedang", "tinggi"]
    ceiling = ladder.index(declared) if declared in ladder else 0

    score = 0
    if intensity >= 0.45:
        score += 1
    if intensity >= 0.7:
        score += 1
    if evidence >= 0.4 and n_elevated >= 1:
        score += 1
    if n_elevated >= 2:
        score += 1

    return ladder[min(score, ceiling)]


def score(
    explanation: dict[str, Any],
    top: int | None = None,
    saturation: float | None = None,
    min_intensity: float | None = None,
) -> dict[str, Any]:
    """Nilai seluruh deskriptor wheel terhadap satu hasil penjelasan XAI.

    Mengembalikan term terurut menurut intensitas, plus rollup per kategori
    agar UI bisa menampilkan diagram ring ala roda aroma.
    """
    top = config.WHEEL_TOP_TERMS if top is None else top
    saturation = config.WHEEL_SATURATION_Z if saturation is None else saturation
    min_intensity = config.WHEEL_MIN_INTENSITY if min_intensity is None else min_intensity

    prediction = explanation.get("prediction") or {}
    sensor_description = prediction.get("sensor_description") or {}
    if not sensor_description:
        raise WheelError(
            "Penjelasan tidak memuat 'prediction.sensor_description'; "
            "panggil /explain lebih dulu sebelum menghitung term roda aroma."
        )

    z_scores = {sensor: float(info.get("z", 0.0)) for sensor, info in sensor_description.items()}
    contributions = _normalize_contributions(_contribution_index(explanation))

    scored: list[dict[str, Any]] = []
    for term in taxonomy()["descriptors"]:
        intensity, elevated, agreement, coverage = _intensity(z_scores, term["sensors"], saturation)
        if intensity < min_intensity:
            continue

        per_sensor = []
        for sensor in term["sensors"]:
            z = round(float(z_scores.get(sensor, 0.0)), 4)
            per_sensor.append(
                {
                    "sensor": sensor,
                    "z": z,
                    "contribution": round(contributions.get(sensor, 0.0), 4),
                    "direction": "mendukung" if z >= 0 else "melawan",
                }
            )

        # Sensor pendukung dengan z-score tertinggi menentukan arah kesimpulan.
        peak = max(per_sensor, key=lambda item: item["z"])
        supporting = [item["sensor"] for item in per_sensor if item["z"] >= 0]
        evidence = max((item["contribution"] for item in per_sensor), default=0.0)

        scored.append(
            {
                "id": term["id"],
                "label": term["label"],
                "label_en": term.get("label_en"),
                "category": term["category"],
                "subcategory": term["subcategory"],
                "intensity": round(intensity, 4),
                "confidence": _confidence_label(
                    intensity, evidence, len(elevated), term.get("confidence", "rendah")
                ),
                "sensors": supporting or term["sensors"],
                "sensor_detail": per_sensor,
                "peak_sensor": peak["sensor"],
                "vocals": term.get("vocals", []),
                "basis": term.get("basis", ""),
                "claim_limit": term.get("claim_limit", ""),
                "xai_evidence": round(evidence, 4),
            }
        )

    scored.sort(key=lambda t: (t["intensity"], t["xai_evidence"]), reverse=True)
    top_terms = scored[:top]

    rollup: dict[str, dict[str, Any]] = {}
    for term in scored:
        bucket = rollup.setdefault(
            term["category"], {"category": term["category"], "intensity": 0.0, "terms": []}
        )
        bucket["intensity"] += term["intensity"]
        bucket["terms"].append(term["id"])

    for bucket in rollup.values():
        bucket["intensity"] = round(bucket["intensity"], 4)
        bucket["terms"] = bucket["terms"][:top]

    categories = {c["id"]: c for c in taxonomy()["categories"]}
    rollup_list = []
    for bucket in rollup.values():
        meta = categories.get(bucket["category"], {})
        rollup_list.append(
            {
                **bucket,
                "label": meta.get("label", bucket["category"]),
                "label_id": meta.get("label_id", bucket["category"]),
                "description": meta.get("description", ""),
            }
        )
    rollup_list.sort(key=lambda item: item["intensity"], reverse=True)

    data = taxonomy()
    return {
        "source": data.get("source", {}),
        "provisional": bool(data.get("provisional")),
        "provisional_reason": data.get("provisional_reason", ""),
        "rings": data.get("rings", []),
        "method": {
            "primary_signal": "z-score sensor terhadap mean 15 sampel teh",
            "secondary_signal": "|kontribusi| SHAP sebagai bukti pendukung",
            "saturation_z": saturation,
            "min_intensity": min_intensity,
            "n_candidates": len(scored),
            "n_returned": len(top_terms),
        },
        "terms": top_terms,
        "category_rollup": rollup_list,
    }


# --------------------------------------------------------------------------- #
# Leksikon untuk prompt LLM
# --------------------------------------------------------------------------- #


def prompt_lexicon() -> list[dict[str, Any]]:
    """Daftar term yang boleh disebut Gemini, lengkap dengan sensor sahnya.

    Ini satu-satunya daftar term yang boleh muncul di prompt, baik di Python
    maupun di PHP, sehingga tidak ada lagi risko sinkronisasi.
    """
    categories = {c["id"]: c for c in taxonomy()["categories"]}
    subcategories = {s["id"]: s for s in taxonomy()["subcategories"]}

    rows = []
    for term in taxonomy()["descriptors"]:
        category = categories.get(term["category"], {})
        subcategory = subcategories.get(term["subcategory"], {})
        rows.append(
            {
                "id": term["id"],
                "label": term["label"],
                "label_en": term.get("label_en"),
                "category": term["id"] if False else category.get("id"),
                "category_label": category.get("label_id", term["category"]),
                "subcategory": subcategory.get("label_id", term["subcategory"]),
                "sensors": term["sensors"],
                "vocals": term.get("vocals", []),
                "basis": term.get("basis", ""),
                "claim_limit": term.get("claim_limit", ""),
            }
        )
    return rows


def claim_limits() -> list[str]:
    """Batasan klaim global, digabung dengan ``claim_limit`` per term."""
    base = [
        "Sensor T-Nose adalah MOS non-selektif. Respons hanya menunjukkan INDIKASI "
        "kecenderungan gas tertentu, bukan deteksi spesifik senyawa aroma.",
        "Tidak boleh menyimpulkan kandungan senyawa spesifik (mis. linalool ppm) dari nilai sensor; "
        "butuh GC-MS atau instrumen laboratorium khusus.",
        "Klaster dari mode unsupervised BUKAN kategori mutu teh. Hanya pengelompokan pola aroma.",
        "Skor/nomor kode yang tertera pada dataset adalah nomor sampel, bukan nilai mutu. "
        "Tidak boleh dipakai sebagai ground truth kualitas.",
        "Deskripsi aroma bersifat hipotesis yang didukung pola sensor, bukan penentuan oleh panelis.",
        "Semua output LLM harus menyertakan 'sensor pendukung' sehingga bisa diverifikasi oleh pengguna.",
        "Gunakan kata 'indikasi', bukan 'terdeteksi'.",
    ]
    return base


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Utilitas roda aroma teh T-Nose XAI.")
    parser.add_argument("--verify", action="store_true", help="Validasi wheel_taxonomy.json.")
    parser.add_argument("--lexicon", action="store_true", help="Cetak leksikon untuk prompt.")
    args = parser.parse_args()

    try:
        if args.lexicon:
            print(json.dumps(prompt_lexicon(), indent=2, ensure_ascii=False))
        else:
            data = taxonomy()
            print(f"Taksonomi valid: {len(data['categories'])} kategori, "
                  f"{len(data['subcategories'])} subkategori, {len(data['descriptors'])} deskriptor.")
            if data.get("provisional"):
                print(f"PERINGATAN: taksonomi masih provisional. {data.get('provisional_reason', '')}")
    except WheelError as exc:
        raise SystemExit(f"GAGAL: {exc}") from exc
