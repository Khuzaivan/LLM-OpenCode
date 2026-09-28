"""Black-box model + Explainable AI untuk T-Nose green tea.

Dua mode operasi:

* ``supervised``  - Random Forest dilatih pada label organoleptik (Class / Score)
                    dari tim T-Nose. Dipakai bila ``labels.csv`` tersedia.
* ``unsupervised``- KMeans memisahkan sampel menjadi kelompok aroma, lalu sebuah
                    Random Forest *surrogate* dilatih untuk mereplikasi fungsi
                    keanggotaan kelompok tersebut. Fungsi keanggotaan inilah yang
                    dijadikan black box oleh LIME/DALEX.

Mengapa unsupervised tetap bisa "dijelaskan": LIME dan DALEX hanya membutuhkan
sebuah fungsi ``predict()``. Surrogate Random Forest memenuhi syarat itu, sehingga
kita tetap mendapat atribusi per-sensor yang numerically verifiable, bukan
sekadar narasi LLM.

Semua feature dinormalisasi menjadi z-score terhadap mean/SH dataset supaya
kontribusi antar sensor bisa dibandingkan langsung oleh LLM.
"""

from __future__ import annotations

import json
import statistics
import warnings
from dataclasses import dataclass, field
from typing import Any, Callable

import joblib
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
    mean_absolute_error,
    r2_score,
)
from sklearn.model_selection import LeaveOneOut

import config
import dataset as dataset_module

warnings.filterwarnings("ignore", category=UserWarning)
warnings.filterwarnings("ignore", category=FutureWarning)


class ModelNotReadyError(RuntimeError):
    pass


@dataclass
class FeatureSpace:
    """Ruang feature z-score beserta cara mengembalikannya ke satuan sensor."""

    sensors: list[str]
    center: dict[str, float]
    spread: dict[str, float]

    def to_frame(self, rows: list[dict]) -> pd.DataFrame:
        raw = pd.DataFrame([{s: float(r[s]) for s in self.sensors} for r in rows], columns=self.sensors)
        return pd.DataFrame(self.normalize(raw), columns=self.sensors, index=raw.index)

    def normalize(self, raw: pd.DataFrame) -> np.ndarray:
        center = np.array([self.center[s] for s in self.sensors])
        spread = np.array([max(self.spread[s], 1e-9) for s in self.sensors])
        return (raw[self.sensors].to_numpy(dtype=float) - center) / spread

    def denormalize(self, values: np.ndarray) -> pd.DataFrame:
        center = np.array([self.center[s] for s in self.sensors])
        spread = np.array([self.spread[s] for s in self.sensors])
        return pd.DataFrame(values * spread + center, columns=self.sensors)

    def describe_row(self, row: dict) -> dict[str, dict[str, float | str]]:
        """Ringkasan per sensor: nilai mentah, z-score, dan label relatif."""
        out: dict[str, dict[str, float | str]] = {}
        for sensor in self.sensors:
            value = float(row[sensor])
            z = (value - self.center[sensor]) / max(self.spread[sensor], 1e-9)
            if z >= 0.8:
                band = "TINGGI"
            elif z <= -0.8:
                band = "RENDAH"
            else:
                band = "NORMAL"
            out[sensor] = {
                "value": round(value, 3),
                "z": round(z, 4),
                "band": band,
                "dataset_mean": round(self.center[sensor], 3),
                "dataset_stdev": round(self.spread[sensor], 3),
            }
        return out


@dataclass
class ModelBundle:
    mode: str
    target_kind: str
    target_description: str
    feature_space: FeatureSpace
    model: Any
    frame: pd.DataFrame
    sample_ids: list[str]
    targets: np.ndarray
    classes: list[str] = field(default_factory=list)
    clusters: dict[str, int] = field(default_factory=dict)
    cluster_profile: dict[str, Any] = field(default_factory=dict)
    pca: Any = None
    metrics: dict[str, Any] = field(default_factory=dict)

    def predict_proba(self, z: np.ndarray) -> np.ndarray:
        if self.target_kind == "classification":
            return np.asarray(self.model.predict_proba(z))
        raise ModelNotReadyError("predict_proba hanya tersedia pada mode klasifikasi")

    def predict(self, z: np.ndarray) -> np.ndarray:
        if self.target_kind == "regression":
            return np.asarray(self.model.predict(z))
        return np.asarray(self.model.predict_proba(z)[:, 1])


# --------------------------------------------------------------------------- #
# Feature space
# --------------------------------------------------------------------------- #


def build_feature_space(samples: list[dict]) -> FeatureSpace:
    center: dict[str, float] = {}
    spread: dict[str, float] = {}
    for sensor in config.SENSORS:
        column = [float(s[sensor]) for s in samples]
        center[sensor] = statistics.fmean(column)
        spread[sensor] = statistics.pstdev(column) or 1.0
    return FeatureSpace(sensors=list(config.SENSORS), center=center, spread=spread)


def sensor_reference_table(space: FeatureSpace, rows: list[dict]) -> list[dict]:
    """Rentang min-max observasi aktual, dipakai LLM sebagai basis kalimat."""
    table = []
    for sensor in config.SENSORS:
        column = [float(r[sensor]) for r in rows]
        table.append(
            {
                "sensor": sensor,
                "observed_min": round(min(column), 2),
                "observed_max": round(max(column), 2),
                "dataset_mean": round(space.center[sensor], 2),
                "dataset_stdev": round(space.spread[sensor], 2),
            }
        )
    return table


# --------------------------------------------------------------------------- #
# Mode resolution
# --------------------------------------------------------------------------- #


def resolve_mode(bundle: dict) -> str:
    requested = (config.MODE or "auto").lower()
    if requested in (config.MODE_SUPERVISED, config.MODE_UNSUPERVISED):
        return requested
    if bundle["n_labeled_class"] >= config.MIN_ROWS_FOR_SUPERVISED:
        return config.MODE_SUPERVISED
    return config.MODE_UNSUPERVISED


# --------------------------------------------------------------------------- #
# Evaluasi Leave-One-Out (n=15, jadi ini pilihan yang paling jujur)
# --------------------------------------------------------------------------- #


def _loo_classification_metrics(model_fn: Callable[[], Any], z: np.ndarray, y: np.ndarray) -> dict:
    if len(np.unique(y)) < 2:
        return {"status": "tidak_dapat_evaluasi", "reason": "kurang dari 2 kelas pada label"}

    accs, baccs, f1s = [], [], []
    for train_index, test_index in LeaveOneOut().split(z):
        y_train, y_test = y[train_index], y[test_index]
        if len(np.unique(y_train)) < 2:
            continue
        model = model_fn()
        model.fit(z[train_index], y_train)
        pred = model.predict(z[test_index])
        accs.append(accuracy_score(y_test, pred))
        baccs.append(balanced_accuracy_score(y_test, pred, zero_division=0))
        f1s.append(f1_score(y_test, pred, zero_division=0))

    if not accs:
        return {"status": "tidak_dapat_evaluasi", "reason": "tidak ada fold yang valid"}

    return {
        "status": "ok",
        "scheme": "LeaveOneOut pada level sampel teh (setara GroupKFold pada 900 baris mentah)",
        "n_folds": len(accs),
        "accuracy_mean": round(float(np.mean(accs)), 4),
        "accuracy_std": round(float(np.std(accs)), 4),
        "balanced_accuracy_mean": round(float(np.mean(baccs)), 4),
        "f1_mean": round(float(np.mean(f1s)), 4),
    }


def _loo_regression_metrics(model_fn: Callable[[], Any], z: np.ndarray, y: np.ndarray) -> dict:
    maes, r2s = [], []
    for train_index, test_index in LeaveOneOut().split(z):
        model = model_fn()
        model.fit(z[train_index], y[train_index])
        pred = model.predict(z[test_index])
        maes.append(mean_absolute_error(y[test_index], pred))
        r2s.append(r2_score(y[test_index], pred))

    return {
        "status": "ok",
        "scheme": "LeaveOneOut pada level sampel teh",
        "n_folds": len(maes),
        "mae_mean": round(float(np.mean(maes)), 4),
        "mae_std": round(float(np.std(maes)), 4),
        "r2_mean": round(float(np.mean(r2s)), 4),
    }


# --------------------------------------------------------------------------- #
# Training
# --------------------------------------------------------------------------- #


def _rf_classifier() -> RandomForestClassifier:
    return RandomForestClassifier(
        n_estimators=config.N_ESTIMATORS,
        random_state=config.RANDOM_STATE,
        min_samples_leaf=1,
        class_weight="balanced_subsample",
    )


def _rf_regressor() -> RandomForestRegressor:
    return RandomForestRegressor(
        n_estimators=config.N_ESTIMATORS,
        random_state=config.RANDOM_STATE,
    )


def _kmeans_labels(z: np.ndarray, k: int) -> np.ndarray:
    k = max(2, min(k, len(z)))
    kmeans = KMeans(n_clusters=k, random_state=config.RANDOM_STATE, n_init=20)
    return kmeans.fit_predict(z), kmeans


def train(n_clusters: int = 3) -> ModelBundle:
    bundle = dataset_module.load_dataset()
    samples = bundle["samples"]
    if len(samples) < 3:
        raise ModelNotReadyError(
            f"Dataset hanya berisi {len(samples)} sampel; butuh minimal 3 untuk membangun model."
        )

    space = build_feature_space(samples)
    frame = space.to_frame(samples)
    z = frame.to_numpy()
    sample_ids = [str(s["sample_id"]) for s in samples]

    mode = resolve_mode(bundle)
    metrics: dict[str, Any] = {
        "trained_at": pd.Timestamp.now().isoformat(),
        "mode": mode,
        "n_samples": len(samples),
        "n_readings": bundle["n_readings"],
        "n_sensors": len(config.SENSORS),
        "random_state": config.RANDOM_STATE,
        "n_estimators": config.N_ESTIMATORS,
        "label_availability": {
            "n_labeled_class": bundle["n_labeled_class"],
            "n_labeled_score": bundle["n_labeled_score"],
            "labels_file_present": bool(config.LABELS_CSV.exists()),
        },
    }

    if mode == config.MODE_SUPERVISED and bundle["n_labeled_class"] >= config.MIN_ROWS_FOR_SUPERVISED:
        return _train_supervised(samples, space, frame, z, sample_ids, metrics)
    return _train_unsupervised(samples, space, frame, z, sample_ids, metrics, n_clusters)


def _train_supervised(
    samples: list[dict],
    space: FeatureSpace,
    frame: pd.DataFrame,
    z: np.ndarray,
    sample_ids: list[str],
    metrics: dict,
) -> ModelBundle:
    """ supervised: pakai Class bila ada, atau Score bila tersedia."""
    has_class = any(s.get("class") for s in samples)
    has_score = any(s.get("score") for s in samples)

    if has_class:
        classes = sorted({str(s["class"]) for s in samples if s.get("class")})
        y = np.array([1 if str(s.get("class")) == classes[0] else 0 for s in samples])
        if has_score:
            scores = [float(s["score"]) for s in samples if s.get("score")]
            if len(scores) == len(samples):
                order = np.argsort(scores)
                y = np.zeros(len(samples), dtype=int)
                y[order[len(samples) // 2 :]] = 1
        model = _rf_classifier()
        model.fit(z, y)
        metrics["classification"] = _loo_classification_metrics(_rf_classifier, z, y)
        metrics["classification"]["positive_class"] = classes[0]
        metrics["classification"]["all_classes"] = classes
        return ModelBundle(
            mode=config.MODE_SUPERVISED,
            target_kind="classification",
            target_description=f"kelas mutu '{classes[0]}' (1) vs sisanya (0)",
            feature_space=space,
            model=model,
            frame=frame,
            sample_ids=sample_ids,
            targets=y,
            classes=classes,
            metrics=metrics,
        )

    if has_score:
        y = np.array([float(s["score"]) for s in samples])
        model = _rf_regressor()
        model.fit(z, y)
        metrics["regression"] = _loo_regression_metrics(_rf_regressor, z, y)
        return ModelBundle(
            mode=config.MODE_SUPERVISED,
            target_kind="regression",
            target_description="skor organoleptik (regresi)",
            feature_space=space,
            model=model,
            frame=frame,
            sample_ids=sample_ids,
            targets=y,
            metrics=metrics,
        )

    raise ModelNotReadyError("Mode supervised diminta tetapi tidak ada label yang bisa dipakai.")


def _train_unsupervised(
    samples: list[dict],
    space: FeatureSpace,
    frame: pd.DataFrame,
    z: np.ndarray,
    sample_ids: list[str],
    metrics: dict,
    n_clusters: int = 3,
) -> ModelBundle:
    k = max(2, min(int(n_clusters), len(samples)))
    cluster_ids, kmeans = _kmeans_labels(z, k)
    cluster_map = {sid: int(c) for sid, c in zip(sample_ids, cluster_ids)}

    # Surrogate Random Forest yang mereplikasi fungsi keanggotaan cluster.
    model = _rf_classifier()
    model.fit(z, cluster_ids)

    metrics["clustering"] = {
        "algorithm": "KMeans pada feature z-score",
        "k": int(k),
        "inertia": round(float(kmeans.inertia_), 4),
        "n_samples": len(samples),
    }
    metrics["surrogate"] = {
        "purpose": "fungsi prediksi yang bisa dijelaskan oleh LIME/DALEX",
        "algorithm": "RandomForestClassifier pada label cluster",
        "train_accuracy": round(float(model.score(z, cluster_ids)), 4),
    }
    metrics["classification"] = {
        "status": "proxy",
        "note": (
            "Tidak ada ground truth. Metrik diukur terhadap label cluster, "
            "hanya mengukur seberapa baik surrogate mereplikasi cluster, "
            "BUKAN akurasi klasifikasi aroma."
        ),
    }

    profile = _cluster_profile(samples, cluster_ids, space)
    pca = PCA(n_components=2, random_state=config.RANDOM_STATE)
    pca.fit(z)

    return ModelBundle(
        mode=config.MODE_UNSUPERVISED,
        target_kind="classification",
        target_description="keanggotaan kelompok aroma hasil KMeans",
        feature_space=space,
        model=model,
        frame=frame,
        sample_ids=sample_ids,
        targets=cluster_ids,
        clusters=cluster_map,
        cluster_profile=profile,
        pca=pca,
        metrics=metrics,
    )


def _cluster_profile(samples: list[dict], cluster_ids: np.ndarray, space: FeatureSpace) -> dict:
    """Profil per cluster: rata-rata z-score tiap sensor + urutan kontribusi."""
    profile: dict[str, Any] = {}
    for cluster in sorted(set(int(c) for c in cluster_ids)):
        members = [s for s, c in zip(samples, cluster_ids) if int(c) == cluster]
        means = {sensor: statistics.fmean(float(m[sensor]) for m in members) for sensor in config.SENSORS}
        z_scores = {
            sensor: (means[sensor] - space.center[sensor]) / max(space.spread[sensor], 1e-9)
            for sensor in config.SENSORS
        }
        ranking = sorted(z_scores.items(), key=lambda kv: kv[1], reverse=True)
        profile[str(cluster)] = {
            "n_samples": len(members),
            "sample_ids": [str(m["sample_id"]) for m in members],
            "mean_values": {k: round(v, 3) for k, v in means.items()},
            "mean_z": {k: round(v, 4) for k, v in z_scores.items()},
            "top_sensors": [{"sensor": k, "z": round(v, 4)} for k, v in ranking[:5]],
            "bottom_sensors": [{"sensor": k, "z": round(v, 4)} for k, v in ranking[-3:]],
        }
    return profile


# --------------------------------------------------------------------------- #
# Persistence
# --------------------------------------------------------------------------- #


def save(bundle: ModelBundle) -> None:
    joblib.dump(
        {
            "mode": bundle.mode,
            "target_kind": bundle.target_kind,
            "target_description": bundle.target_description,
            "feature_space": bundle.feature_space,
            "model": bundle.model,
            "sample_ids": bundle.sample_ids,
            "targets": bundle.targets,
            "clusters": bundle.clusters,
            "cluster_profile": bundle.cluster_profile,
            "pca": bundle.pca,
            "metrics": bundle.metrics,
        },
        config.REGRESSOR_PATH if bundle.target_kind == "regression" else config.CLASSIFIER_PATH,
    )
    config.METRICS_PATH.write_text(
        json.dumps(bundle.metrics, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def load() -> ModelBundle:
    for path in (config.CLASSIFIER_PATH, config.REGRESSOR_PATH):
        if not path.exists():
            continue
        blob = joblib.load(path)
        space: FeatureSpace = blob["feature_space"]
        # Frame harus dibangun ulang dari dataset saat ini supaya selalu sinkron
        # dengan data terbaru, bukan sekadar serialisasi saat training.
        bundle = dataset_module.load_dataset()
        samples = bundle["samples"]
        frame = space.to_frame(samples)
        return ModelBundle(
            mode=blob["mode"],
            target_kind=blob["target_kind"],
            target_description=blob["target_description"],
            feature_space=space,
            model=blob["model"],
            frame=frame,
            sample_ids=[str(s["sample_id"]) for s in samples],
            targets=blob["targets"],
            classes=list(getattr(blob["model"], "classes_", [])),
            clusters=blob.get("clusters", {}),
            cluster_profile=blob.get("cluster_profile", {}),
            pca=blob.get("pca"),
            metrics=blob.get("metrics", {}),
        )
    raise ModelNotReadyError(
        f"Model belum dilatih. Jalankan: conda run -n tnose python train.py (dari {config.SERVICE_DIR})"
    )


def sample_index(bundle: ModelBundle) -> dict[str, int]:
    return {sid: i for i, sid in enumerate(bundle.sample_ids)}


if __name__ == "__main__":
    result = train()
    save(result)
    print(json.dumps(result.metrics, indent=2, ensure_ascii=False))
