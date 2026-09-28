"""Pembacaan & audit dataset T-Nose.

Dataset mentah dari T-Nose berformat "wide" dengan dua baris header dan kolom
Kategori/Score/Class yang sengaja dibiarkan kosong untuk diisi tea-taster.
Modul ini merapikannya menjadi tabel yang siap dilatih.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import statistics
from pathlib import Path

import config


class DatasetError(RuntimeError):
    pass


def _read_rows(path: Path) -> list[list[str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return [row for row in csv.reader(handle) if any(cell.strip() for cell in row)]


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _split_identity(code: str) -> str:
    return code.strip()


def load_readings(path: Path | None = None) -> tuple[list[dict], list[str]]:
    """Baca CSV mentah menjadi list dict per baris pengukuran."""
    source = path or config.DATASET_CSV
    if not source.exists():
        raise DatasetError(f"Dataset tidak ditemukan: {source}")

    rows = _read_rows(source)
    if len(rows) < 3:
        raise DatasetError("Dataset harus punya minimal 2 baris header + 1 data")

    # Baris pertama dataset T-Nose berisi "No,Kode Teh,Sensor,..." sehingga nama
    # sensor berada di baris kedua. Header adalah baris pertama yang memuat
    # seluruh nama sensor.
    header_index = -1
    for index, row in enumerate(rows[:5]):
        candidate = [cell.strip() for cell in row]
        if all(sensor in candidate for sensor in config.SENSORS):
            header = candidate
            header_index = index
            break

    if header_index < 0:
        raise DatasetError(
            "Baris header yang memuat seluruh nama sensor tidak ditemukan. "
            f"Sensor yang diharapkan: {config.SENSORS}"
        )

    records: list[dict] = []
    for row in rows[header_index + 1 :]:
        padded = row + [""] * (len(header) - len(row))
        if not padded[1].strip():
            continue
        values: dict[str, float] = {}
        broken = False
        for sensor in config.SENSORS:
            if sensor not in header:
                raise DatasetError(f"Kolom sensor {sensor} tidak ada di header")
            cell = padded[header.index(sensor)].strip()
            try:
                values[sensor] = float(cell)
            except ValueError:
                broken = True
                break
        if broken:
            continue
        records.append(
            {
                "sample_id": _split_identity(padded[1]),
                "row_number": padded[0].strip(),
                "class": padded[header.index(config.LABEL_CLASS_COLUMN)].strip()
                if config.LABEL_CLASS_COLUMN in header
                else "",
                "score": padded[header.index(config.LABEL_SCORE_COLUMN)].strip()
                if config.LABEL_SCORE_COLUMN in header
                else "",
                "category": padded[header.index(config.LABEL_CATEGORY_COLUMN)].strip()
                if config.LABEL_CATEGORY_COLUMN in header
                else "",
                **values,
            }
        )

    if not records:
        raise DatasetError("Tidak ada baris pengukuran valid di dataset")

    return records, header


def aggregate_samples(records: list[dict]) -> list[dict]:
    """Rata-ratakan semua pengulangan menjadi satu baris per sampel teh."""
    grouped: dict[str, list[dict]] = {}
    for record in records:
        grouped.setdefault(record["sample_id"], []).append(record)

    samples: list[dict] = []
    for sample_id, rows in grouped.items():
        entry: dict[str, object] = {
            "sample_id": sample_id,
            "repeats": len(rows),
        }
        for sensor in config.SENSORS:
            column = [float(r[sensor]) for r in rows]
            entry[sensor] = statistics.fmean(column)
            entry[f"{sensor}_std"] = statistics.pstdev(column) if len(column) > 1 else 0.0
            entry[f"{sensor}_max"] = max(column)
        entry["class"] = next((r["class"] for r in rows if r.get("class")), "")
        entry["score"] = next((r["score"] for r in rows if r.get("score")), "")
        entry["category"] = next((r["category"] for r in rows if r.get("category")), "")
        samples.append(entry)

    samples.sort(key=lambda s: str(s["sample_id"]))
    return samples


def load_labels(path: Path | None = None) -> dict[str, dict[str, str]]:
    """Baca labels.csv (Kode Teh, Class, Score, Kategori) jika tersedia."""
    source = path or config.LABELS_CSV
    if not source.exists():
        return {}

    with source.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        labels: dict[str, dict[str, str]] = {}
        for row in reader:
            key = _split_identity(
                row.get(config.SAMPLE_ID_COLUMN) or row.get("Kode_Teh") or row.get("KodeTeh") or ""
            )
            if not key:
                continue
            labels[key] = {
                "class": (row.get(config.LABEL_CLASS_COLUMN) or "").strip(),
                "score": (row.get(config.LABEL_SCORE_COLUMN) or "").strip(),
                "category": (row.get(config.LABEL_CATEGORY_COLUMN) or "").strip(),
            }
    return labels


def apply_labels(samples: list[dict], labels: dict[str, dict[str, str]]) -> list[dict]:
    for sample in samples:
        label = labels.get(str(sample["sample_id"]))
        if label:
            for key in ("class", "score", "category"):
                if label.get(key):
                    sample[key] = label[key]
    return samples


def load_dataset() -> dict:
    """Pipeline lengkap: baca -> agregat -> tempel label -> ringkas."""
    records, header = load_readings()
    samples = aggregate_samples(records)
    labels = load_labels()
    apply_labels(samples, labels)

    labeled_class = [s for s in samples if s.get("class")]
    labeled_score = [s for s in samples if s.get("score")]

    return {
        "samples": samples,
        "readings": records,
        "header": header,
        "labels": labels,
        "n_readings": len(records),
        "n_samples": len(samples),
        "n_labeled_class": len(labeled_class),
        "n_labeled_score": len(labeled_score),
    }


def _pearson(xs: list[float], ys: list[float]) -> float:
    n = len(xs)
    if n < 2:
        return 0.0
    mx = sum(xs) / n
    my = sum(ys) / n
    num = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
    dx = math.sqrt(sum((a - mx) ** 2 for a in xs))
    dy = math.sqrt(sum((b - my) ** 2 for b in ys))
    if not dx or not dy:
        return 0.0
    return num / (dx * dy)


def _normalized_distance(a: dict, b: dict, cv: dict[str, float]) -> float:
    total = 0.0
    for sensor in config.SENSORS:
        scale = cv.get(sensor, 1.0) or 1.0
        total += ((float(a[sensor]) - float(b[sensor])) / scale) ** 2
    return math.sqrt(total)


def audit() -> dict:
    """Laporan kualitas data yang dipakai untuk pembelaan metodologis."""
    bundle = load_dataset()
    samples = bundle["samples"]
    records = bundle["readings"]

    all_values = {sensor: [float(r[sensor]) for r in records] for sensor in config.SENSORS}
    sensor_stats = {}
    for sensor in config.SENSORS:
        column = all_values[sensor]
        mean = statistics.fmean(column)
        sd = statistics.pstdev(column)
        sensor_stats[sensor] = {
            "mean": round(mean, 3),
            "stdev": round(sd, 3),
            "cv_percent": round(sd / mean * 100, 3) if mean else 0.0,
            "min": min(column),
            "max": max(column),
        }

    cv = {s: sensor_stats[s]["stdev"] / sensor_stats[s]["mean"] for s in config.SENSORS}
    distances = []
    for i in range(len(samples)):
        for j in range(i + 1, len(samples)):
            distances.append(_normalized_distance(samples[i], samples[j], cv))

    sample_numbers = []
    for sample in samples:
        digits = "".join(ch for ch in str(sample["sample_id"]) if ch.isdigit())
        sample_numbers.append(float(digits) if digits else 0.0)
    monotonicity = {
        sensor: round(_pearson(sample_numbers, [float(s[sensor]) for s in samples]), 4)
        for sensor in config.SENSORS
    }

    repeat_counts: dict[str, int] = {}
    for record in records:
        repeat_counts[record["sample_id"]] = repeat_counts.get(record["sample_id"], 0) + 1

    summary_mismatch = []
    if config.SUMMARY_CSV.exists():
        for row in _read_rows(config.SUMMARY_CSV)[1:]:
            if not row or not row[0].strip():
                continue
            key = _split_identity(row[0])
            match = next((s for s in samples if str(s["sample_id"]) == key), None)
            if not match:
                summary_mismatch.append({"sample_id": key, "issue": "tidak ada di dataset detail"})
                continue
            for sensor in config.SENSORS:
                if sensor not in row:
                    continue
                try:
                    stated = float(row[row.index(sensor)])
                except ValueError:
                    continue
                recomputed = float(match[sensor])
                if abs(stated - recomputed) > 0.5 * max(1.0, abs(recomputed) * 0.01):
                    summary_mismatch.append(
                        {
                            "sample_id": key,
                            "sensor": sensor,
                            "ringkasan": round(stated, 3),
                            "hasil_rekomputasi": round(recomputed, 3),
                        }
                    )

    return {
        "dataset_sha256": sha256_of(config.DATASET_CSV),
        "n_readings": bundle["n_readings"],
        "n_samples": bundle["n_samples"],
        "n_sensors": len(config.SENSORS),
        "sensors": config.SENSORS,
        "sample_ids": [str(s["sample_id"]) for s in samples],
        "repeats_per_sample": repeat_counts,
        "labels": {
            "file": str(config.LABELS_CSV) if config.LABELS_CSV.exists() else None,
            "n_labeled_class": bundle["n_labeled_class"],
            "n_labeled_score": bundle["n_labeled_score"],
            "supervised_ready": bundle["n_labeled_class"] >= config.MIN_ROWS_FOR_SUPERVISED,
        },
        "sensor_statistics": sensor_stats,
        "sample_separability": {
            "normalized_distance_min": round(min(distances), 2) if distances else None,
            "normalized_distance_median": round(statistics.median(distances), 2) if distances else None,
            "normalized_distance_max": round(max(distances), 2) if distances else None,
            "unit": "dalam satuan SD dalam-sampel",
        },
        "code_number_monotonicity_pearson_r": monotonicity,
        "summary_csv_mismatches": summary_mismatch,
        "warnings": _warnings(bundle, monotonicity, summary_mismatch),
    }


def _warnings(bundle: dict, monotonicity: dict, mismatches: list) -> list[str]:
    notes: list[str] = []
    if bundle["n_labeled_class"] == 0:
        notes.append(
            "Kolom Class kosong pada seluruh baris: mode unsupervised aktif. "
            "Minta label organoleptik ke tim T-Nose agar mode supervised bisa dipakai."
        )
    if any(abs(r) > 0.7 for r in monotonicity.values()):
        notes.append(
            "Beberapa sensor berkorelasi kuat dengan nomor kode teh; "
            "pertimbangkan apakah nomor kode menyimpan informasi mutu."
        )
    if mismatches:
        notes.append(
            f"ringkasan_sensor_teh.csv berbeda dari hasil rekomputasi pada {len(mismatches)} sel."
        )
    notes.append(
        f"n efektif hanya {bundle['n_samples']} sampel. Split wajib GroupKFold per Kode Teh, "
        "bukan split per baris, agar tidak terjadi data leakage."
    )
    return notes


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2, ensure_ascii=False))
