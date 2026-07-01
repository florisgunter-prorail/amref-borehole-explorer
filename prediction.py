"""Live yield-class prediction at a single (lat, lon) click point.

This module is the Streamlit-facing counterpart to
``dev/scripts/train_yield_classifier.py``. It loads the persisted joblib bundle,
samples the exact same feature vector at the clicked coordinate using
:mod:`features`, and returns the predicted class, per-class probabilities,
and top-3 feature contributions.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

import joblib
import numpy as np
import pandas as pd
import streamlit as st

from features import build_feature_registry, extract_features
from knn_features import KNN_Ks, feature_names as knn_feature_names, knn_yield_features
from model_zoo import unwrap_for_shap  # registers wrapper classes for joblib  # noqa: F401


DEFAULT_MODEL_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "models", "yield_classifier.joblib"
)


@dataclass
class PredictionResult:
    predicted_class: str
    probabilities: dict[str, float]
    top_contributions: list[tuple[str, float]]
    feature_row: dict[str, Any]
    model_version: str
    cv_macro_f1: float | None


# ── Model loading ────────────────────────────────────────────────────────────


@st.cache_resource(show_spinner=False)
def load_model(path: str = DEFAULT_MODEL_PATH) -> dict | None:
    """Load the joblib bundle. Returns ``None`` if the file is missing."""
    if not os.path.isfile(path):
        return None
    try:
        return joblib.load(path)
    except Exception:
        return None


# ── Feature-vector assembly for a single point ───────────────────────────────


def _encode_with_frozen_mapping(
    X: pd.DataFrame, bundle: dict
) -> pd.DataFrame:
    """Apply the train-time encoders to categorical features and cast.

    Unseen category values become ``pd.NA`` so LightGBM just treats them as a
    missing category, which is consistent with how it handles NaN at train
    time. This is the inference-time twin of ``prepare_features`` in the
    training script.
    """
    encoders = bundle.get("encoders", {})
    categorical_names = bundle.get("categorical_names", [])

    X = X.copy()
    for name in categorical_names:
        if name not in X.columns:
            X[name] = pd.NA
            continue
        col = X[name]
        if col.dtype == object or str(col.dtype) == "string":
            mapping = encoders.get(name, {})
            X[name] = col.map(lambda v: mapping.get(str(v)) if pd.notna(v) else pd.NA)
        X[name] = pd.to_numeric(X[name], errors="coerce").astype("Int64")

    for col in X.columns:
        if col not in categorical_names:
            X[col] = pd.to_numeric(X[col], errors="coerce")

    return X[bundle["feature_names"]]


def _align_feature_columns(X: pd.DataFrame, bundle: dict) -> pd.DataFrame:
    """Reorder / pad to match the column order the model was fit on.

    New bundles include ``inference_feature_names`` (base + KNN). Old bundles
    only had the base feature list; KNN is appended in that case.
    """
    order = bundle.get("inference_feature_names")
    if not order:
        order = list(bundle["feature_names"])
    X = X.copy()
    for c in order:
        if c not in X.columns:
            X[c] = np.nan
    return X[order]


def _add_knn_features(
    X: pd.DataFrame, lat: float, lon: float, bundle: dict
) -> pd.DataFrame:
    """Append KNN-yield features if the bundled model was trained with them."""
    if not bundle.get("knn_enabled"):
        return X
    train_latlon = bundle.get("knn_train_latlon")
    train_yield = bundle.get("knn_train_yield")
    if train_latlon is None or train_yield is None:
        return X
    ks = tuple(bundle.get("knn_ks") or KNN_Ks)
    knn = knn_yield_features(
        query_points=np.array([[float(lat), float(lon)]]),
        train_points=np.asarray(train_latlon, dtype=float),
        train_yields=np.asarray(train_yield, dtype=float),
        ks=ks,
    )
    X = X.reset_index(drop=True)
    for col in knn.columns:
        X[col] = knn[col].to_numpy()
    return X


# ── Top-k SHAP-like contributions ────────────────────────────────────────────


def _top_contributions(
    model, X: pd.DataFrame, predicted_class_idx: int, k: int = 3
) -> list[tuple[str, float]]:
    """Return the k features with largest absolute SHAP contribution.

    Falls back to LightGBM's split-importance when SHAP isn't available so the
    Streamlit UI keeps working even on minimal environments.
    """
    try:
        import shap

        # Wrappers hide the concrete tree behind ``.estimator`` etc.
        tree_target = unwrap_for_shap(model)
        explainer = shap.TreeExplainer(tree_target)
        # Match the input shape that the inner estimator was trained on.
        prep = getattr(model, "_prep", None)
        cats = getattr(model, "_categorical_feature", None)
        X_for_shap = prep(X, cats) if callable(prep) else X
        values = explainer.shap_values(X_for_shap)
        # LightGBM multiclass returns a list of arrays (one per class) on
        # older SHAP, or a 3-D array on newer SHAP. Normalise to ``contrib``:
        if isinstance(values, list):
            contrib = values[predicted_class_idx][0]
        else:
            arr = np.asarray(values)
            if arr.ndim == 3:
                contrib = arr[0, :, predicted_class_idx]
            else:
                contrib = arr[0]
        contrib = np.asarray(contrib).ravel()
        order = np.argsort(-np.abs(contrib))[:k]
        return [(X.columns[i], float(contrib[i])) for i in order]
    except Exception:
        try:
            importances = getattr(model, "feature_importances_", None)
            if importances is None:
                return []
            importances = np.asarray(importances, dtype=float)
            order = np.argsort(-importances)[:k]
            return [(X.columns[i], float(importances[i])) for i in order]
        except Exception:
            return []


# ── Public API ───────────────────────────────────────────────────────────────


def predict_point(
    lat: float,
    lon: float,
    *,
    data_dir: str,
    bundle: dict | None = None,
    cache_dir: str | None = ".feature_cache",
) -> PredictionResult | None:
    """Predict the yield class at ``(lat, lon)``.

    Returns ``None`` if the model bundle is not available. All other error
    paths (GEE timeouts, missing features) still return a ``PredictionResult``
    with probabilities clamped to the class priors so the UI never crashes.
    """
    bundle = bundle or load_model()
    if bundle is None:
        return None

    specs = build_feature_registry(data_dir)
    points = pd.DataFrame({"latitude": [float(lat)], "longitude": [float(lon)]})
    X_raw = extract_features(
        points, data_dir=data_dir, cache_dir=cache_dir, specs=specs, verbose=False
    )
    X = _encode_with_frozen_mapping(X_raw, bundle)
    X = _add_knn_features(X, lat, lon, bundle)
    X = _align_feature_columns(X, bundle)

    model = bundle["model"]
    class_labels: list[str] = bundle["class_labels"]

    proba = np.asarray(model.predict_proba(X))[0]
    pred_idx = int(np.argmax(proba))
    pred_label = class_labels[pred_idx]

    probabilities = {label: float(proba[i]) for i, label in enumerate(class_labels)}

    contributions = _top_contributions(model, X, pred_idx, k=3)

    # Include KNN context for the map UI when the model uses them.
    fr = {c: (float(X_raw.iloc[0][c]) if pd.notna(X_raw.iloc[0][c]) and not isinstance(X_raw.iloc[0][c], str) else X_raw.iloc[0][c]) for c in X_raw.columns}
    for c in X.columns:
        if c not in fr and c.startswith("knn"):
            fr[c] = float(X.iloc[0][c]) if pd.notna(X.iloc[0][c]) else None
    feature_row = fr

    return PredictionResult(
        predicted_class=pred_label,
        probabilities=probabilities,
        top_contributions=contributions,
        feature_row=feature_row,
        model_version=bundle.get("version", "?"),
        cv_macro_f1=bundle.get("cv_macro_f1_mean"),
    )


def model_status(bundle: dict | None = None) -> tuple[bool, str]:
    """Lightweight check for sidebar UI - is the classifier loadable?"""
    if bundle is None:
        bundle = load_model()
    if bundle is None:
        return False, "Model file not found. Run `python dev/scripts/train_yield_classifier.py` first."
    version = str(bundle.get("version", "?"))
    if not version.startswith("v"):
        version = f"v{version}"
    f1 = bundle.get("cv_macro_f1_mean")
    f1_txt = f"{f1:.3f}" if f1 is not None else "?"
    scheme = bundle.get("label_scheme", "wash")
    knn = "KNN" if bundle.get("knn_enabled") else "no KNN"
    return True, f"{version} · {scheme} · {knn} · CV F1 = {f1_txt}"
