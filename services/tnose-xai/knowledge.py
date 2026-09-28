"""Knowledge base T-Nose: kamus sensor, leksikon aroma, dan batasan klaim.

Isi modul ini adalah sumber kebenaran yang disuntikkan ke prompt Gemini
supaya deskripsi aroma berbasis bukti, bukan karangan. Prinsipnya:

* Sensor MOS (metal oxide semiconductor) **tidak selektif**. Ia merespons
  banyak gas sekaligus, jadi responsnya hanya "indikasi", bukan identifikasi.
* Leksikon aroma **tidak ditulis di sini lagi**. Daftar term aroma berasal dari
  ``wheel_taxonomy.json`` (lihat :mod:`wheel`) supaya hanya ada satu daftar
  tertutup term yang boleh disebut narator, dan supaya istilah roda aroma
  bisa diganti tanpa menyentuh kode.
* Standar acuan teh hijau adalah **SNI 3945:2016** (rujukan ISO 11287),
  sesuai paper sumber Wijaya et al., IEEE Sensors Journal 24(2), 2024, yang
  juga menjadi sumber pemetaan sensor ke senyawa aroma.
"""

from __future__ import annotations

import json
from typing import Any

import config
import dataset as dataset_module
import wheel


class KnowledgeError(RuntimeError):
    pass

_SENSOR_DICTIONARY: dict[str, dict[str, Any]] = {
    "MQ2": {
        "name_id": "MQ-2 (MQ-2 LPG/gas inflamabel)",
        "target_gas": "MQ-2",
        "sensitive_to": [
            "LPG (gas bumi, propana, butana)",
            "metana CH4",
            "etana",
            "etilena",
            "alkohol (etanol, metanol) pada suhu tinggi",
        ],
        "threshold_note": "Respons kuat pada >1000 ppm gas ringan; tidak spesifik.",
        "aroma_link": [
            "aroma api/karakter gosong",
            "senyawa rekton dari proses oksidasi",
        ],
        "selectivity": "rendah",
        "confidence": "kendah",
    },
    "MQ3": {
        "name_id": "MQ-3 (MQ-3 etanol/alkohol)",
        "target_gas": "MQ-3",
        "sensitive_to": [
            "etanol C2H5OH",
            "hidrogen H2",
            "benzena C6H6",
            "toluen",
            "metana",
        ],
        "threshold_note": "Sangat sensitif terhadap uap alkohol; bisa mendeteksi ppm rendah.",
        "aroma_link": [
            "notes alkohol/fermentasi pada aroma teh",
            "aroma bunga hasil fermentasi",
        ],
        "selectivity": "sedang",
        "confidence": "sedang",
    },
    "MQ4": {
        "name_id": "MQ-4 (MQ-4 metana/alkana)",
        "target_gas": "MQ-4",
        "sensitive_to": [
            "metana CH4",
            "propana C3H8",
            "etana",
            "hidrogen",
        ],
        "threshold_note": "Deteksi alkana ringan pada konsentrasi rendah.",
        "aroma_link": [
            "aroma hijau/herba (aldehida CnH2n+1CHO)",
            "senyawa fraksi volatil ringan",
        ],
        "selectivity": "rendah",
        "confidence": "kendah",
    },
    "MQ5": {
        "name_id": "MQ-5 (MQ-5 metana/LPG, sensitivitas tinggi)",
        "target_gas": "MQ-5",
        "sensitive_to": [
            "metana CH4",
            "LPG",
            "propana",
            "butana",
            "hidrogen",
        ],
        "threshold_note": "Deteksi metana pada 200-10000 ppm; dipakai untuk biogas.",
        "aroma_link": [
            "proses pengeringan (asap/panas)",
            "senyawa rekton saat pemanasan",
        ],
        "selectivity": "rendah",
        "confidence": "kendah",
    },
    "MQ6": {
        "name_id": "MQ-6 (MQ-6 LPG/alkohol, sensitivitas tinggi)",
        "target_gas": "MQ-6",
        "sensitive_to": [
            "LPG",
            "alkohol (etanol, metanol)",
            "metana",
            "hidrogen",
            "CO (monooksida karbon)",
        ],
        "threshold_note": "Kombinasional selektivitas; alcohol + LPG di range ppm.",
        "aroma_link": [
            "notes floral/alkoholik",
            "aroma buah matang",
        ],
        "selectivity": "rendah",
        "confidence": "kendah",
    },
    "MQ7": {
        "name_id": "MQ-7 (MQ-7 CO, potensial tinggi)",
        "target_gas": "MQ-7",
        "sensitive_to": [
            "CO (monooksida karbon)",
            "H2 (hidrogen)",
            "NH3 (amonia)",
            "etilena",
            "etanol",
        ],
        "threshold_note": "Sangat sensitif CO (10-300 ppm) dan H2; dipakai untuk monitoring ruang.",
        "aroma_link": [
            "indikasi pyroolisis/karbonisasi",
            "senyawa penanda proses escur",
        ],
        "selectivity": "rendah",
        "confidence": "kendah",
    },
    "MQ135": {
        "name_id": "MQ-135 (MQ-135 VOC multi-gas)",
        "target_gas": "MQ-135",
        "sensitive_to": [
            "benzena",
            "toluen",
            "etil benzol",
            "xylen",
            "alkohol",
            "ammonia",
            "VOC umum (BVOC)",
        ],
        "threshold_note": "Sensitif terhadap VOC luas termasuk alkohol dan amonia.",
        "aroma_link": [
            "notes aromatik/floral",
            "senyawa terfumilasi",
        ],
        "selectivity": "rendah",
        "confidence": "kendah",
    },
    "MQ138": {
        "name_id": "MQ-138 (MQ-138 VOC multi-gas)",
        "target_gas": "MQ-138",
        "sensitive_to": [
            "etanol",
            "metilbenzena (toluen)",
            "dimetilbenzena (xilen)",
            "VOC aromatik",
        ],
        "threshold_note": "Sensitif terhadap hidrokarbon aromatik dan alkohol.",
        "aroma_link": [
            "aroma bunga (linalool, geraniol)",
            "notes-manis floral",
        ],
        "selectivity": "rendah",
        "confidence": "kendah",
    },
    "TGS2602": {
        "name_id": "TGS 2602 (FIGARO VOC multi)",
        "target_gas": "TGS 2602",
        "sensitive_to": [
            "alkohol (etanol, metanol, isopropanol)",
            "hidrokarbon VOC",
            "gas-air monoton"],
        "threshold_note": "Sensitif ethanol tinggi; bisa terdeteksi deteksi ppm rendah.",
        "aroma_link": [
            "notes alkoholik/fermentasi",
            "proses oksidasi ringan",
        ],
        "selectivity": "rendah",
        "confidence": "sedang",
    },
    "TGS2620": {
        "name_id": "TGS 2620 (FIGARO metana/etilena)",
        "target_gas": "TGS 2620",
        "sensitive_to": [
            "metana",
            "etilena",
            "hidrogen",
            "hidrokarbon ringan",
        ],
        "threshold_note": "Alarm metana; respons etilena kuat; VOC ringan lain.",
        "aroma_link": [
            "senyawa alkana/hidrokarbon",
            "aroma herbal/herba",
        ],
        "selectivity": "rendah",
        "confidence": "kendah",
    },
}

# Leksikon aroma TIDAK lagi didefinisikan di modul ini. Daftar tertutup term
# aroma berasal dari wheel_taxonomy.json lewat wheel.prompt_lexicon(), sehingga
# istilah roda aroma bisa diganti tanpa menyentuh kode Python maupun PHP.
_AROMA_LEXICON_PLACEHOLDER = wheel.prompt_lexicon()

_STANDARDS: list[dict[str, Any]] = [
    {
        "id": "SNI 3945:2016",
        "title": "Standar Nasional Indonesia: Teh Hijau - Persyaratan Mutu",
        "used_for": "acuan deskripsi karakteristik teh hijau: laras, warna, aroma, rasa",
        "note": "Rujukan standar ini adalah ISO 11287. Standar memeriksa mutu, bukan "
        "komposisi gas, sehingga aroma tetap bersifat deskriptif.",
        "source": "Wijaya et al., IEEE Sensors Journal 24(2), 15 Januari 2024, hlm. 1883",
    },
    {
        "id": "SNI 01-3847-1995",
        "title": "Standar Nasional Indonesia: Teh Hitam - Persyaratan Mutu",
        "used_for": "acuan deskripsi karakteristik teh hitam, bila someday dipakai",
        "note": "Tidak relevan untuk teh hijau; dipertahankan sebagai konteks literatur.",
    },
]

_CLAIM_LIMITS: list[str] = [
    "Sensor T-Nose adalah MOS non-selektif. Respons hanya menunjukkan INDIKASI "
    "kecenderungan gas tertentu, bukan deteksi spesifik senyawa aroma.",
    "Tidak boleh menyimpulkan kandungan senyawa spesifik (mis. linalool ppm) dari nilai sensor; "
    "butuh GC-MS atau instrumen laboratorium khusus.",
    "Klaster dari mode unsupervised BUKAN kategori mutu teh. Hanya pengelompokan pola aroma.",
    "Skor/nomor kode yang tertera pada dataset adalah nomor sampel, bukan nilai mutu. "
    "Tidak boleh dipakai sebagai ground truth kualitas.",
    "Deskripsi aroma bersifat hipotesis yang didukung pola sensor, bukan penentuan oleh panelis.",
    "Semua output LLM harus menyertakan 'sensor pendukung' sehingga bisa diverifikasi oleh pengguna.",
]


def _methodology() -> dict[str, Any]:
    """Ringkasan metodologi dengan angka yang dibaca dari dataset, bukan di-hardcode.

    Nilai lama (900/15/60) dibuat konstan padahal dataset bisa berubah. Sekarang
    diambil dari ``dataset.load_dataset()`` supaya manifest tidak pernah
    menampilkan jumlah yang berbeda dengan data yang benar-benar dilatih.
    """
    payload: dict[str, Any] = {
        "features": config.SENSORS,
        "normalization": "z-score terhadap mean/std seluruh sampel teh",
        "mode": f"{config.MODE} (supervised bila label organoleptik tersedia, "
        "selain itu unsupervised: KMeans + RF surrogate)",
    }

    try:
        data = dataset_module.load_dataset()
    except dataset_module.DatasetError as exc:
        payload["data_unavailable"] = str(exc)
        return payload

    repeats: dict[str, int] = {}
    for record in data["readings"]:
        repeats[record["sample_id"]] = repeats.get(record["sample_id"], 0) + 1

    values = list(repeats.values()) or [0]
    payload.update(
        {
            "n_readings": data["n_readings"],
            "n_samples": data["n_samples"],
            "repeats_per_sample": {
                "min": min(values),
                "max": max(values),
                "uniform": len(set(values)) == 1,
            },
            "n_labeled_class": data["n_labeled_class"],
            "n_labeled_score": data["n_labeled_score"],
        }
    )
    return payload


def _build() -> dict[str, Any]:
    try:
        lexicon = wheel.prompt_lexicon()
        wheel_source = wheel.taxonomy().get("source", {})
        provisional = bool(wheel.taxonomy().get("provisional"))
    except wheel.WheelError as exc:
        # Leksikon kosong akan membuat narasi ditolak oleh validasi, jadi lebih
        # baik gagal keras di sini daripada diam-diam menghasilkan prompt buta.
        raise KnowledgeError(f"Leksikon aroma tidak dapat dimuat: {exc}") from exc

    return {
        "sensor_dictionary": _SENSOR_DICTIONARY,
        "aroma_lexicon": lexicon,
        "wheel_categories": wheel.taxonomy()["categories"],
        "wheel_source": wheel_source,
        "wheel_provisional": provisional,
        "standards": _STANDARDS,
        "claim_limits": wheel.claim_limits(),
        "methodology": _methodology(),
    }


def knowledge_base() -> dict[str, Any]:
    return _build()


def sensor_reference() -> dict[str, dict[str, Any]]:
    return _SENSOR_DICTIONARY


def dump(path: Any) -> str:
    data = _build()
    target = path or (config.PROJECT_ROOT / "storage" / "app" / "knowledge" / "tnose" / "knowledge.json")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return str(target)


if __name__ == "__main__":
    print(dump(None))
