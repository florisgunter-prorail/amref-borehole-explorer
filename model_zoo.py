"""Model wrappers shared by the training script and the Streamlit predictor.

Pickling a wrapper defined in ``__main__`` would make it unloadable from
anywhere else; keeping these classes in a proper importable module guarantees
that ``joblib.load`` in :mod:`prediction` resolves the right types.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def to_numeric_frame(X: pd.DataFrame) -> pd.DataFrame:
    """Cast every column to ``float64`` for sklearn-style estimators."""
    out = X.copy()
    for col in out.columns:
        out[col] = pd.to_numeric(out[col], errors="coerce").astype("float64")
    return out


class SklearnClassifierAdapter:
    """Uniform interface over LightGBM and sklearn-style classifiers."""

    def __init__(self, estimator, *, kind: str, numeric_only: bool = False):
        self.estimator = estimator
        self.kind = kind
        self.numeric_only = numeric_only
        self.feature_names_ = None

    def _prep(self, X, categorical_feature=None):
        return to_numeric_frame(X) if self.numeric_only else X

    def fit(self, X, y, *, yield_raw=None, categorical_feature=None):
        self._categorical_feature = list(categorical_feature or [])
        X_fit = self._prep(X, categorical_feature)
        self.feature_names_ = list(X_fit.columns)
        if self.kind == "lgbm":
            self.estimator.fit(X_fit, y, categorical_feature=categorical_feature)
        else:
            self.estimator.fit(X_fit, y)
        return self

    def predict_proba(self, X):
        cats = getattr(self, "_categorical_feature", [])
        X_fit = self._prep(X, categorical_feature=cats)
        return self.estimator.predict_proba(X_fit)

    def predict(self, X):
        return np.argmax(self.predict_proba(X), axis=1)

    @property
    def feature_importances_(self):
        imp = getattr(self.estimator, "feature_importances_", None)
        if imp is None:
            final = getattr(self.estimator, "steps", [])
            if final:
                inner = final[-1][1]
                imp = getattr(inner, "feature_importances_", None)
        return np.asarray(imp) if imp is not None else np.zeros(0)


def unwrap_for_shap(model: Any) -> Any:
    """Return the underlying tree model for :mod:`shap`'s TreeExplainer."""
    inner = getattr(model, "estimator", None)
    if inner is not None:
        if hasattr(inner, "steps"):
            inner = inner.steps[-1][1]
        return inner
    return model
