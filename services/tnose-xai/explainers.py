"""Explainable AI: DALEX (Break Down + SHAP + Variable Importance) dan LIME.

Modul ini membungkus pustaka dalex/lime sehingga Laravel hanya perlu menerima
JSON. Setiap metode mengembalikan daftar kontribusi per sensor beserta arahnya,
sehingga LLM (Gemini) bisa wajib menyertakan sensor yang paling berpengaruh
dalam deskripsi aroma - inilah yang membuat output LLM dapat diverifikasi
(lihat ``eval.py`` untuk uji fidelity).

Struktur ``.result`` dari dalex 1.8:

* BreakDown / Shap -> kolom ``variable``, ``variable_value``, ``contribution``
  dengan baris ``intercept`` di urutan dekomposisi. Shap menambah kolom ``B``
  sehingga harus dirata-ratakan antar-path.
* VariableImportance -> kolom ``variable`` dan ``dropout_loss``.
"""

from __future__ import annotations

import warnings
from typing import Any

import dalex as dx
import numpy as np
import pandas as pd
from lime.lime_tabular import LimeTabularExplainer

import config
import models

warnings.filterwarnings("ignore")

_EXPLAINER_CACHE: dict[str, dx.Explainer] = {}

_SENTINEL_PREFIXES = ("intercept", "_full_model_", "_baseline_", "prediction")


class ExplanationError(RuntimeError):
    pass


# --------------------------------------------------------------------------- #
# Internals
# --------------------------------------------------------------------------- #


def _is_sentinel(name: str) -> bool:
    lowered = str(name).strip().lower()
    return any(lowered.startswith(prefix) for prefix in _SENTINEL_PREFIXES)


def _to_float(value: Any) -> float | None:
    """Dalex mengisi variable_value baris intercept dengan string kosong."""
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return None if np.isnan(result) else result


def _sensor_from_lime_rule(rule: str) -> str:
    """LIME mengembalikan rule seperti "MQ2 <= -0.81"; ambil nama sensornya saja."""
    for operator in ("<=", ">=", "<", ">", "="):
        if operator in rule:
            return rule.split(operator)[0].strip()
    return rule.strip()


def _explainer(bundle: models.ModelBundle) -> dx.Explainer:
    key = f"{bundle.mode}:{bundle.target_kind}:{id(bundle.model)}"
    if key in _EXPLAINER_CACHE:
        return _EXPLAINER_CACHE[key]

    background = bundle.frame.copy()

    if bundle.target_kind == "regression":
        explainer = dx.Explainer(
            model=bundle.model,
            data=background,
            y=bundle.targets,
            label="T-Nose RF Regressor",
            model_type="regression",
        )
    else:
        explainer = dx.Explainer(
            model=bundle.model,
            data=background,
            y=np.asarray(bundle.model.predict_proba(background.to_numpy())[:, 1], dtype=float),
            label="T-Nose RF Classifier",
            model_type="classification",
            predict_function=lambda m, X: np.asarray(m.predict_proba(X)[:, 1], dtype=float),
        )

    _EXPLAINER_CACHE[key] = explainer
    return explainer


def _observation(bundle: models.ModelBundle, row: dict) -> tuple[pd.DataFrame, np.ndarray]:
    frame = bundle.feature_space.to_frame([row])
    return frame, bundle.feature_space.normalize(frame)


def _prediction_summary(bundle: models.ModelBundle, z: np.ndarray) -> dict[str, Any]:
    if bundle.target_kind == "regression":
        return {"value": round(float(bundle.model.predict(z)[0]), 4), "scale": "skor regresi"}

    proba = np.asarray(bundle.model.predict_proba(z))[0]
    classes = list(getattr(bundle.model, "classes_", range(len(proba))))
    positive = float(proba[1]) if len(proba) > 1 else float(proba[0])
    return {
        "value": round(positive, 4),
        "scale": "probabilitas kelas positif",
        "probabilities": {str(classes[i]): round(float(p), 4) for i, p in enumerate(proba)},
    }


def _rank(rows: list[dict[str, Any]], top: int) -> list[dict[str, Any]]:
    return sorted(rows, key=lambda r: abs(r["contribution"]), reverse=True)[:top]


def _positive_negative(
    rows: list[dict[str, Any]], positive_label: str, negative_label: str
) -> list[dict[str, Any]]:
    for row in rows:
        row["direction"] = positive_label if row["contribution"] > 0 else negative_label
    return rows


# --------------------------------------------------------------------------- #
# DALEX
# --------------------------------------------------------------------------- #


def dalex_breakdown(bundle: models.ModelBundle, row: dict, top: int = 10) -> dict[str, Any]:
    try:
        explainer = _explainer(bundle)
        frame, z = _observation(bundle, row)
        result = explainer.predict_parts(frame, type="break_down").result

        baseline = None
        rows: list[dict[str, Any]] = []
        for _, item in result.iterrows():
            if _is_sentinel(item["variable"]):
                baseline = _to_float(item["cumulative"])
                continue
            contribution = _to_float(item["contribution"])
            if contribution is None:
                continue
            rows.append(
                {
                    "sensor": str(item["variable"]).split(" = ")[0].strip(),
                    "value_z": _to_float(item["variable_value"]),
                    "contribution": round(contribution, 6),
                }
            )

        rows = _positive_negative(
            _rank(rows, top), "menaikkan prediksi", "menurunkan prediksi"
        )
        return {
            "method": "DALEX Break Down",
            "explanation": "Prediksi dipecah dari baseline (intercept) menuju hasil akhir, "
            "satu sensor pada satu waktu, sehingga terlihat urutan kontribusi tiap sensor.",
            "baseline": baseline,
            "prediction": _prediction_summary(bundle, z),
            "features": rows,
        }
    except Exception as exc:  # noqa: BLE001
        raise ExplanationError(f"DALEX breakdown gagal: {exc}") from exc


def dalex_shap(bundle: models.ModelBundle, row: dict, top: int = 10) -> dict[str, Any]:
    try:
        explainer = _explainer(bundle)
        frame, _ = _observation(bundle, row)
        result = explainer.predict_parts(
            frame, type="shap", B=25, random_state=config.RANDOM_STATE
        ).result

        grouped = (
            result.assign(
                sensor=result["variable"].astype(str).str.split(" = ").str[0].str.strip()
            )
            .groupby("sensor", as_index=False)["contribution"]
            .mean()
        )

        rows = [
            {
                "sensor": str(item["sensor"]),
                "contribution": round(_to_float(item["contribution"]) or 0.0, 6),
            }
            for _, item in grouped.iterrows()
            if not _is_sentinel(item["sensor"])
        ]
        rows = _positive_negative(
            _rank(rows, top), "menaikkan prediksi", "menurunkan prediksi"
        )
        return {
            "method": "DALEX SHAP",
            "explanation": "Shapley value: kontribusi rata-rata sensor atas semua kemungkinan "
            "urutan conditioning, sehingga bebas dari bias urutan seperti Break Down.",
            "features": rows,
        }
    except Exception as exc:  # noqa: BLE001
        raise ExplanationError(f"DALEX shap gagal: {exc}") from exc


def global_importance(bundle: models.ModelBundle, top: int = 10) -> dict[str, Any]:
    """Permutation importance - kontribusi sensor terhadap performa model secara global."""
    try:
        explainer = _explainer(bundle)
        result = explainer.model_parts().result

        rows = [
            {
                "sensor": str(item["variable"]),
                "importance": round(_to_float(item["dropout_loss"]) or 0.0, 6),
            }
            for _, item in result.iterrows()
            if not _is_sentinel(item["variable"])
        ]
        rows.sort(key=lambda r: r["importance"], reverse=True)
        return {
            "method": "DALEX Variable Importance (permutation)",
            "explanation": "Seberapa besar drop performa model bila satu sensor diacak. "
            "Ini persepsi global terhadap model, bukan penjelasan per-sampel.",
            "features": rows[:top],
        }
    except Exception as exc:  # noqa: BLE001
        raise ExplanationError(f"Variable importance gagal: {exc}") from exc


# --------------------------------------------------------------------------- #
# LIME
# --------------------------------------------------------------------------- #


def lime_explain(bundle: models.ModelBundle, row: dict, top: int = 8) -> dict[str, Any]:
    try:
        frame, z = _observation(bundle, row)
        background = bundle.frame.to_numpy(dtype=float)

        if bundle.target_kind == "regression":
            def predict_fn(array: np.ndarray) -> np.ndarray:
                return np.asarray(bundle.model.predict(array), dtype=float)

            mode = "regression"
        else:
            def predict_fn(array: np.ndarray) -> np.ndarray:
                # LIME mode="classification" mewajibkan matriks probabilitas
                # (n_samples x n_classes), bukanvektor 1-D.
                return np.asarray(bundle.model.predict_proba(array), dtype=float)

            mode = "classification"

        lime = LimeTabularExplainer(
            training_data=background,
            feature_names=list(config.SENSORS),
            class_names=["di luar kelompok target", "kelompok target"],
            mode=mode,
            random_state=config.RANDOM_STATE,
        )

        explanation = lime.explain_instance(
            z[0],
            predict_fn,
            num_features=min(config.LIME_NUM_FEATURES, len(config.SENSORS)),
            num_samples=1500,
        )

        rows = [
            {
                "sensor": _sensor_from_lime_rule(str(rule)),
                "rule": str(rule),
                "weight": round(float(weight), 6),
                "contribution": round(float(weight), 6),
            }
            for rule, weight in explanation.as_list()
        ]
        rows = _positive_negative(
            _rank(rows, top), "mendorong ke kelompok target", "menyeimbang ke kelompok target"
        )
        return {
            "method": "LIME (Local Interpretable Model-agnostic Explanations)",
            "explanation": "LIME fitting model linear lokal di sekitar observasi ini. "
            "Koefisien positif = sensor yang mendorong ke kelompok target, "
            "negatif = sensor yang menahannya.",
            "intercept": round(float(explanation.intercept[1]), 6),
            "local_prediction": round(float(explanation.local_pred[0]), 6),
            "features": rows,
        }
    except Exception as exc:  # noqa: BLE001
        raise ExplanationError(f"LIME gagal: {exc}") from exc


# --------------------------------------------------------------------------- #
# Agregator
# --------------------------------------------------------------------------- #


def explain_all(bundle: models.ModelBundle, row: dict) -> dict[str, Any]:
    """Hitung LIME + Break Down + SHAP + Variable Importance dalam satu panggilan."""
    methods: dict[str, Any] = {}
    errors: dict[str, str] = {}

    for key, fn in (
        ("lime", lambda: lime_explain(bundle, row)),
        ("breakdown", lambda: dalex_breakdown(bundle, row)),
        ("shap", lambda: dalex_shap(bundle, row)),
        ("global_importance", lambda: global_importance(bundle)),
    ):
        try:
            methods[key] = fn()
        except ExplanationError as exc:
            errors[key] = str(exc)

    return {
        "methods": methods,
        "errors": errors,
        "raw_sensors": {s: round(float(row[s]), 3) for s in config.SENSORS},
        "sensor_description": bundle.feature_space.describe_row(row),
    }


def top_sensors(explanation: dict[str, Any], method: str = "lime", n: int = 5) -> list[str]:
    """Ambil daftar sensor paling berpengaruh - dipakai sebagai ground truth uji fidelity."""
    method_data = (explanation.get("methods") or {}).get(method) or {}
    features = method_data.get("features") or []
    return [str(f["sensor"]) for f in features[:n]]
