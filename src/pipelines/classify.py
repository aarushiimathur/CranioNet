# classify.py

"""
pipeline/classify.py
====================
Loads trained model pkl files and runs predictions.
"""

from __future__ import annotations
from pathlib import Path
import numpy as np
import pandas as pd
import joblib

_cache: dict[str, object] = {}

LABEL_MAPPINGS = {
    "v2_mandible_width":       ["narrow", "medium", "broad"],
    "v2_chin_projection":      ["narrow", "medium", "broad"],
    "v3_prognathism":          ["flat", "moderate", "projected"],
    "v3_nasal_profile":        ["low_angle", "mid_angle", "high_angle"],
    "v4_preservation":         ["good", "partial", "poor"],
    "fusion_mandible":         ["narrow", "medium", "broad"],
    "fusion_chin":             ["narrow", "medium", "broad"],
    "fusion_v1_nasal_width":   ["narrow", "medium", "broad"],
    "fusion_v3_prognathism":   ["flat", "moderate", "projected"],
    "fusion_v4_preservation":  ["good", "partial", "poor"],
}

def _decode(key: str, pred) -> str:
    mapping = LABEL_MAPPINGS.get(key, [])
    idx = int(pred)
    return mapping[idx] if idx < len(mapping) else str(pred)

def _load(path: str) -> object:
    if path not in _cache:
        p = Path(path)
        if not p.exists():
            raise FileNotFoundError(f"Model not found: {path}")
        _cache[path] = joblib.load(path)
    return _cache[path]

def _row(features: dict, cols: list) -> pd.DataFrame:
    return pd.DataFrame([{c: features.get(c, np.nan) for c in cols}])

def _predict_safe(model, row_df: pd.DataFrame):
    try:
        pred = model.predict(row_df)[0]
        proba = model.predict_proba(row_df)[0]
        return pred, proba
    except Exception:
        arr = row_df.values
        pred = model.predict(arr)[0]
        proba = model.predict_proba(arr)[0]
        return pred, proba


# =========================
# VIEW 1
# =========================
def classify_view1(features: dict, model_path: str, prefer: str = "rf") -> dict:
    bundle = _load(model_path)
    fc = bundle["feature_cols"]

    row = pd.DataFrame([{c: features.get(c, np.nan) for c in fc}])
    row = row.fillna(0)

    row_imp = bundle["imputer"].transform(row)
    row_imp_df = pd.DataFrame(row_imp, columns=fc)

    models = bundle["svm_models"] if prefer == "svm" else bundle["rf_models"]

    results = {}
    for label in bundle["labels"]:
        try:
            le = bundle["label_encoders"][label]
            pred, proba = _predict_safe(models[label], row_imp_df)

            results[label] = {
                "label": le.inverse_transform([pred])[0],
                "confidence": float(proba.max()),
            }
            results[f"{label}_enc"] = int(pred)
            results[f"{label}_proba"] = proba.tolist()

        except Exception as e:
            print(f"VIEW1 ERROR [{label}]: {e}")
            results[label] = {"error": str(e)}
            results[f"{label}_enc"] = 0

    return results


# =========================
# VIEW 2
# =========================
def classify_view2(features: dict, v1_predictions: dict, mandible_path: str, chin_path: str) -> dict:

    merged = dict(features)
    for lbl in ["v1_nasal_width", "v1_nasal_height", "v1_facial_width", "v1_midface_proj"]:
        merged[lbl] = v1_predictions.get(f"{lbl}_enc", 0)

    results = {}

    # Mandible
    try:
        svm = _load(mandible_path)
        row = _row(merged, list(svm.feature_names_in_))
        row = row.fillna(0)
        pred, proba = _predict_safe(svm, row)
        results["v2_mandible_width"] = {
            "label": _decode("v2_mandible_width", pred),
            "confidence": float(proba.max()),
        }
    except Exception as e:
        results["v2_mandible_width"] = {"error": str(e)}

    # Chin
    try:
        rf = _load(chin_path)
        row = _row(merged, list(rf.feature_names_in_))
        row = row.fillna(0)
        pred, proba = _predict_safe(rf, row)
        results["v2_chin_projection"] = {
            "label": _decode("v2_chin_projection", pred),
            "confidence": float(proba.max()),
        }
    except Exception as e:
        results["v2_chin_projection"] = {"error": str(e)}

    return results


# =========================
# VIEW 3
# =========================
VIEW3_FEATURES = [
    "nasal_profile_raw_norm",
    "upper_lower_ratio_norm",
    "orbital_nasal_ratio_norm",
    "nose_face_ratio_norm",
]

def classify_view3(features: dict, prog_path: str, nasal_path: str) -> dict:
    results = {}

    try:
        model = _load(prog_path)
        row = _row(features, VIEW3_FEATURES)
        row = row.fillna(0)
        pred, proba = _predict_safe(model, row)
        results["v3_prognathism"] = {
            "label": _decode("v3_prognathism", pred),
            "confidence": float(proba.max()),
        }
    except Exception as e:
        results["v3_prognathism"] = {"error": str(e)}

    try:
        model = _load(nasal_path)
        row = _row(features, VIEW3_FEATURES)
        row = row.fillna(0)
        pred, proba = _predict_safe(model, row)
        results["v3_nasal_profile"] = {
            "label": _decode("v3_nasal_profile", pred),
            "confidence": float(proba.max()),
        }
    except Exception as e:
        results["v3_nasal_profile"] = {"error": str(e)}

    return results


# =========================
# VIEW 4
# =========================
def classify_view4(features: dict, model_path: str) -> dict:
    try:
        model = _load(model_path)
        row = _row(features, list(model.feature_names_in_))
        row = row.fillna(0)
        pred, proba = _predict_safe(model, row)
        return {
            "v4_preservation": {
                "label": _decode("v4_preservation", pred),
                "confidence": float(proba.max()),
            }
        }
    except Exception as e:
        return {"v4_preservation": {"error": str(e)}}


# =========================
# FUSION
# =========================
def classify_fusion(all_features: dict, model_path: str) -> dict:
    try:
        bundle = _load(model_path)
    except Exception:
        return {"fusion": {"error": "model missing"}}

    feature_cols = bundle["features"]
    models = bundle["models"]

    row = _row(all_features, feature_cols)
    row = row.fillna(0)

    results = {}
    for name, model in models.items():
        try:
            pred, proba = _predict_safe(model, row)
            key = f"fusion_{name}"
            results[key] = {
                "label": _decode(key, pred),
                "confidence": float(proba.max()),
            }
        except Exception as e:
            results[f"fusion_{name}"] = {"error": str(e)}

    return results
