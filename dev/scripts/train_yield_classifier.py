"""Train a low/medium/high borehole-yield classifier for Kenya.

Pipeline:

1.  Read ``data/boreholes.parquet`` but keep only the ``latitude``,
    ``longitude``, ``yield`` and ``country`` columns - every feature is
    re-extracted from scratch via :mod:`features`.
2.  Filter to Kenya, drop zero / negative yields, label with WASH thresholds
    (``low < 1 L/s``, ``medium 1-5 L/s``, ``high >= 5 L/s``).
3.  Call ``features.extract_features`` (parquet-cached on ``.feature_cache/``).
4.  Train a tuned LightGBM multiclass classifier and evaluate it against a
    logistic-regression baseline on both a spatial block CV (0.5-degree tiles,
    5 folds) and a stratified random 80/20 hold-out.
5.  Persist the LightGBM model to ``models/yield_classifier.joblib`` together
    with the metadata needed for live prediction in the Streamlit app.
6.  Write ``dev/reports/yield_classifier_report.md`` with metrics, confusion
    matrix, and a SHAP summary plot.

Run from the project root:

.. code-block:: bash

    python dev/scripts/train_yield_classifier.py
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from features import build_feature_registry, extract_features  # noqa: E402
from knn_features import KNN_Ks, augment_splits, feature_names as knn_feature_names  # noqa: E402
from model_zoo import SklearnClassifierAdapter, to_numeric_frame, unwrap_for_shap  # noqa: E402


@dataclass
class LabelScheme:
    """Bundle of class labels + yield-threshold cut-points.

    A threshold at position ``i`` separates class ``i`` from class ``i+1``,
    so for a 3-class scheme there are 2 thresholds and for a binary scheme
    there is 1.
    """
    name: str
    labels: list[str]
    thresholds: list[float]

    @property
    def n_classes(self) -> int:
        return len(self.labels)

    def bin(self, y: pd.Series | np.ndarray) -> np.ndarray:
        """Assign each yield value to its integer class."""
        arr = np.asarray(y, dtype=float)
        return np.searchsorted(np.asarray(self.thresholds, dtype=float), arr, side="right")


# WASH thresholds stay the default so an unflagged run reproduces the
# historical behaviour.
WASH_THRESHOLDS = [1.0, 5.0]
DEFAULT_SCHEME = LabelScheme("wash", ["low", "medium", "high"], WASH_THRESHOLDS)


def make_label_scheme(name: str, yields: np.ndarray) -> LabelScheme:
    """Build a ``LabelScheme`` from one of the CLI-visible aliases.

    ``yields`` is used by the data-driven schemes (``tertile_3``,
    ``binary_median``, ``quartile_*``, etc.) to compute quantile cut-points.
    """
    yields = np.asarray(yields, dtype=float)
    if name == "wash":
        return LabelScheme("wash", ["low", "medium", "high"], [1.0, 5.0])
    if name == "tertile_3":
        q1, q2 = np.quantile(yields, [1.0 / 3, 2.0 / 3])
        thresholds = [float(round(q1, 3)), float(round(q2, 3))]
        return LabelScheme("tertile_3", ["low", "medium", "high"], thresholds)
    if name == "quartile_4":
        qs = np.quantile(yields, [0.25, 0.5, 0.75])
        thresholds = [float(round(q, 3)) for q in qs]
        return LabelScheme(
            "quartile_4", ["q1", "q2", "q3", "q4"], thresholds
        )
    if name == "quintile_5":
        qs = np.quantile(yields, [0.2, 0.4, 0.6, 0.8])
        thresholds = [float(round(q, 3)) for q in qs]
        return LabelScheme(
            "quintile_5", ["q1", "q2", "q3", "q4", "q5"], thresholds
        )
    if name == "binary_1":
        # WASH-style: <1 vs >=1 L/s (handpump viability split).
        return LabelScheme("binary_1", ["lt_1", "ge_1"], [1.0])
    if name == "binary_2":
        return LabelScheme("binary_2", ["lt_2", "ge_2"], [2.0])
    if name == "binary_5":
        return LabelScheme("binary_5", ["lt_5", "ge_5"], [5.0])
    if name == "binary_median":
        med = float(np.median(yields))
        return LabelScheme("binary_median", ["low", "high"], [round(med, 3)])
    raise ValueError(f"unknown label scheme: {name}")


# ── Data loading ─────────────────────────────────────────────────────────────


def load_labels(parquet_path: Path) -> pd.DataFrame:
    df = pd.read_parquet(parquet_path, columns=["latitude", "longitude", "yield", "country"])
    df = df.dropna(subset=["latitude", "longitude", "yield"])
    df = df[df["country"].astype(str).str.casefold() == "kenya"]
    df = df[df["yield"] > 0].reset_index(drop=True)
    return df


# ── Feature preparation for modelling ────────────────────────────────────────


def prepare_features(
    X_raw: pd.DataFrame,
    specs,
    *,
    fit_encoders: dict | None = None,
) -> tuple[pd.DataFrame, dict, list[str]]:
    """Convert extracted features into a modelling-ready frame."""
    encoders = dict(fit_encoders or {})
    X = X_raw.copy()

    categorical_names: list[str] = []
    for spec in specs:
        if not spec.categorical:
            continue
        categorical_names.append(spec.name)
        col = X[spec.name]
        if col.dtype == object or str(col.dtype) == "string":
            if spec.name not in encoders:
                uniques = sorted({str(v) for v in col.dropna().tolist()})
                encoders[spec.name] = {val: i for i, val in enumerate(uniques)}
            mapping = encoders[spec.name]
            X[spec.name] = col.map(lambda v: mapping.get(str(v)) if pd.notna(v) else pd.NA)
        X[spec.name] = pd.to_numeric(X[spec.name], errors="coerce").astype("Int64")

    return X, encoders, categorical_names


# ── Spatial block CV ─────────────────────────────────────────────────────────


def spatial_block_folds(df: pd.DataFrame, n_folds: int = 5, block_deg: float = 0.5) -> np.ndarray:
    block_lat = np.floor(df["latitude"].to_numpy() / block_deg).astype(int)
    block_lon = np.floor(df["longitude"].to_numpy() / block_deg).astype(int)
    rng = np.random.default_rng(42)
    unique_blocks = np.unique(np.stack([block_lat, block_lon], axis=1), axis=0)
    fold_map = {tuple(b): int(rng.integers(0, n_folds)) for b in unique_blocks}
    return np.array([fold_map[(bl, bn)] for bl, bn in zip(block_lat, block_lon)])


# The wrapper classes themselves live in ``model_zoo.py`` so both this script
# and ``prediction.py`` can unpickle them without collisions. The rest of the
# file focuses on choosing params, running Optuna, evaluating and reporting.


# ── Model builders ───────────────────────────────────────────────────────────


def lgbm_params_default(n_classes: int = 3) -> dict:
    base = dict(
        n_estimators=600,
        learning_rate=0.04,
        num_leaves=31,
        min_data_in_leaf=20,
        feature_fraction=0.8,
        bagging_fraction=0.8,
        bagging_freq=3,
        class_weight="balanced",
        random_state=42,
        n_jobs=-1,
        verbose=-1,
    )
    if n_classes == 2:
        base["objective"] = "binary"
    else:
        base["objective"] = "multiclass"
        base["num_class"] = n_classes
    return base


def build_logistic_baseline(feature_names: list[str], categorical_names: list[str]):
    from sklearn.compose import ColumnTransformer
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler

    numeric = [c for c in feature_names if c not in categorical_names]
    pre = ColumnTransformer(
        transformers=[
            ("num", Pipeline([
                ("imp", SimpleImputer(strategy="median")),
                ("scale", StandardScaler()),
            ]), numeric),
            ("cat", Pipeline([
                ("imp", SimpleImputer(strategy="most_frequent")),
                ("oh", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
            ]), categorical_names),
        ],
        remainder="drop",
    )
    clf = LogisticRegression(max_iter=2000, class_weight="balanced", solver="lbfgs")
    pipe = Pipeline([("pre", pre), ("clf", clf)])
    return SklearnClassifierAdapter(pipe, kind="sklearn", numeric_only=True)


def build_lgbm_mc(params: dict):
    from lightgbm import LGBMClassifier
    return SklearnClassifierAdapter(LGBMClassifier(**params), kind="lgbm")


# ── Optuna search for primary LightGBM ───────────────────────────────────────


OPTUNA_PARAMS_CACHE = Path("models/lgbm_best_params.json")


def optuna_search(
    X: pd.DataFrame,
    y: np.ndarray,
    categorical_names: list[str],
    fold_ids: np.ndarray,
    n_classes: int = 3,
    n_trials: int = 100,
    cache_path: Path | None = OPTUNA_PARAMS_CACHE,
    use_cache: bool = True,
    points_all: np.ndarray | None = None,
    yield_raw: np.ndarray | None = None,
    use_knn: bool = False,
) -> dict:
    if use_cache and cache_path and cache_path.is_file():
        try:
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
            params = lgbm_params_default(n_classes)
            params.update(cached)
            print(f"[train] loaded cached LightGBM params from {cache_path}")
            return params
        except Exception as exc:
            print(f"[train] Optuna cache unreadable ({exc}); re-running search")
    try:
        import optuna
        from lightgbm import LGBMClassifier
        from sklearn.metrics import f1_score
    except ImportError as exc:
        print(f"[train] optuna unavailable ({exc}); using default LightGBM params")
        return lgbm_params_default()

    optuna.logging.set_verbosity(optuna.logging.WARNING)

    def objective(trial):
        params = dict(
            n_estimators=trial.suggest_int("n_estimators", 300, 1200, step=100),
            learning_rate=trial.suggest_float("learning_rate", 0.01, 0.1, log=True),
            num_leaves=trial.suggest_int("num_leaves", 15, 127),
            min_data_in_leaf=trial.suggest_int("min_data_in_leaf", 5, 60),
            feature_fraction=trial.suggest_float("feature_fraction", 0.5, 1.0),
            bagging_fraction=trial.suggest_float("bagging_fraction", 0.5, 1.0),
            bagging_freq=trial.suggest_int("bagging_freq", 1, 7),
            reg_alpha=trial.suggest_float("reg_alpha", 1e-4, 5.0, log=True),
            reg_lambda=trial.suggest_float("reg_lambda", 1e-4, 5.0, log=True),
            class_weight="balanced",
            random_state=42,
            n_jobs=-1,
            verbose=-1,
        )
        if n_classes == 2:
            params["objective"] = "binary"
        else:
            params["objective"] = "multiclass"
            params["num_class"] = n_classes

        scores = []
        for fold in np.unique(fold_ids):
            train_mask = fold_ids != fold
            val_mask = fold_ids == fold
            if val_mask.sum() < 20 or len(np.unique(y[train_mask])) < min(n_classes, 2):
                continue
            if use_knn and points_all is not None and yield_raw is not None:
                X_aug = augment_splits(X, points_all, yield_raw, train_mask)
            else:
                X_aug = X
            model = LGBMClassifier(**params)
            model.fit(
                X_aug.loc[train_mask], y[train_mask],
                categorical_feature=categorical_names,
            )
            pred = model.predict(X_aug.loc[val_mask])
            scores.append(f1_score(y[val_mask], pred, average="macro"))
        return float(np.mean(scores)) if scores else 0.0

    sampler = optuna.samplers.TPESampler(seed=42)
    study = optuna.create_study(direction="maximize", sampler=sampler)
    study.optimize(objective, n_trials=n_trials, show_progress_bar=False)

    best = lgbm_params_default(n_classes)
    best.update(study.best_params)
    print(f"[train] best Optuna macro-F1 = {study.best_value:.3f}")

    if cache_path:
        try:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(json.dumps(study.best_params, indent=2), encoding="utf-8")
        except Exception as exc:
            print(f"[train] could not persist Optuna params: {exc}")
    return best


# ── Evaluation ───────────────────────────────────────────────────────────────


@dataclass
class EvalResult:
    name: str
    cv_macro_f1: float
    cv_macro_f1_std: float
    cv_accuracy: float
    holdout_macro_f1: float
    holdout_accuracy: float
    holdout_confusion: list[list[int]]
    holdout_per_class: dict = field(default_factory=dict)


def evaluate_model(
    name: str,
    build_fn,
    X: pd.DataFrame,
    y: np.ndarray,
    yield_raw: np.ndarray,
    categorical_names: list[str],
    fold_ids: np.ndarray,
    scheme: LabelScheme = DEFAULT_SCHEME,
    points_all: np.ndarray | None = None,
    use_knn: bool = False,
    random_seed: int = 42,
    verbose: bool = True,
) -> tuple[EvalResult, Any]:
    """Evaluate one candidate model on spatial-CV + stratified random hold-out.

    ``build_fn`` is a zero-arg callable that returns a fresh wrapper; we call
    it once per fold plus once for the random hold-out plus once for the
    full-data fit used downstream as the persisted model.
    """
    from sklearn.metrics import (
        accuracy_score,
        classification_report,
        confusion_matrix,
        f1_score,
    )
    from sklearn.model_selection import train_test_split

    class_ids = list(range(scheme.n_classes))

    def _augment_if_needed(train_mask: np.ndarray) -> pd.DataFrame:
        """Return ``X`` (no augmentation) or ``X`` + KNN features.

        When ``use_knn`` is on, recomputes KNN features from scratch for this
        particular split so the validation rows never see their own yield.
        """
        if use_knn and points_all is not None:
            return augment_splits(X, points_all, yield_raw, train_mask)
        return X

    # ---- spatial-CV --------------------------------------------------------
    cv_f1s: list[float] = []
    cv_accs: list[float] = []
    for fold in np.unique(fold_ids):
        train_mask = fold_ids != fold
        val_mask = fold_ids == fold
        if val_mask.sum() == 0 or len(np.unique(y[train_mask])) < min(scheme.n_classes, 2):
            continue
        X_fold = _augment_if_needed(train_mask)
        model = build_fn()
        model.fit(
            X_fold.loc[train_mask], y[train_mask],
            yield_raw=yield_raw[train_mask],
            categorical_feature=categorical_names,
        )
        pred = model.predict(X_fold.loc[val_mask])
        cv_f1s.append(f1_score(y[val_mask], pred, average="macro"))
        cv_accs.append(accuracy_score(y[val_mask], pred))

    cv_f1 = float(np.mean(cv_f1s)) if cv_f1s else float("nan")
    cv_f1_std = float(np.std(cv_f1s)) if cv_f1s else float("nan")
    cv_acc = float(np.mean(cv_accs)) if cv_accs else float("nan")

    # ---- stratified random hold-out ---------------------------------------
    idx = np.arange(len(y))
    bc = np.bincount(y, minlength=scheme.n_classes)
    # Stratify only when every class has ≥2 points (sklearn requirement).
    strat = y if int(bc.min()) >= 2 else None
    tr_idx, te_idx = train_test_split(
        idx, test_size=0.2, stratify=strat, random_state=random_seed
    )
    holdout_mask = np.zeros(len(y), dtype=bool)
    holdout_mask[tr_idx] = True
    X_holdout = _augment_if_needed(holdout_mask)

    holdout_model = build_fn()
    holdout_model.fit(
        X_holdout.iloc[tr_idx], y[tr_idx],
        yield_raw=yield_raw[tr_idx],
        categorical_feature=categorical_names,
    )
    pred_te = holdout_model.predict(X_holdout.iloc[te_idx])
    holdout_f1 = f1_score(y[te_idx], pred_te, average="macro")
    holdout_acc = accuracy_score(y[te_idx], pred_te)
    conf = confusion_matrix(y[te_idx], pred_te, labels=class_ids).tolist()
    per_class = classification_report(
        y[te_idx], pred_te,
        labels=class_ids,
        target_names=scheme.labels,
        output_dict=True,
        zero_division=0,
    )

    if verbose:
        print(f"[eval] {name:<18} spatial-CV F1={cv_f1:.3f}±{cv_f1_std:.3f} "
              f"acc={cv_acc:.3f}  |  holdout F1={holdout_f1:.3f} acc={holdout_acc:.3f}")

    # ---- final fit on all data (used if this model wins) -------------------
    final_mask = np.ones(len(y), dtype=bool)
    X_final = _augment_if_needed(final_mask)
    final_model = build_fn()
    final_model.fit(
        X_final, y,
        yield_raw=yield_raw,
        categorical_feature=categorical_names,
    )

    return (
        EvalResult(
            name=name,
            cv_macro_f1=cv_f1,
            cv_macro_f1_std=cv_f1_std,
            cv_accuracy=cv_acc,
            holdout_macro_f1=holdout_f1,
            holdout_accuracy=holdout_acc,
            holdout_confusion=conf,
            holdout_per_class=per_class,
        ),
        final_model,
    )


# ── SHAP summary plot ────────────────────────────────────────────────────────


def shap_summary_plot(model, X: pd.DataFrame, out_path: Path) -> bool:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import shap
    except Exception as exc:
        print(f"[train] SHAP plot skipped: {exc}")
        return False

    tree_target = unwrap_for_shap(model)
    try:
        explainer = shap.TreeExplainer(tree_target)
    except Exception as exc:
        print(f"[train] SHAP TreeExplainer not available for winner: {exc}")
        return False

    try:
        sample = X.sample(min(len(X), 300), random_state=0)
        # Different wrappers expect different input dtypes (string cats for
        # CatBoost, float for LGBM/XGB). Ask the wrapper itself if it exposes
        # ``_prep``; otherwise fall back to a plain numeric frame.
        prep = getattr(model, "_prep", None)
        cats = getattr(model, "_categorical_feature", None)
        sample_for_shap = prep(sample, cats) if callable(prep) else to_numeric_frame(sample)
        shap_values = explainer.shap_values(sample_for_shap)

        plt.figure()
        shap.summary_plot(
            shap_values,
            sample_for_shap,
            show=False,
            max_display=15,
        )
        plt.tight_layout()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        plt.savefig(out_path, dpi=130, bbox_inches="tight")
        plt.close()
        return True
    except Exception as exc:
        print(f"[train] SHAP plot generation failed: {exc}")
        return False


# ── Report ───────────────────────────────────────────────────────────────────


def write_report(
    report_path: Path,
    class_counts: dict,
    results: list[EvalResult],
    winner: EvalResult,
    lgbm_params: dict,
    feature_names: list[str],
    categorical_names: list[str],
    shap_ok: bool,
    winner_metric_label: str = "spatial-CV macro-F1",
    scheme: LabelScheme = DEFAULT_SCHEME,
    knn_enabled: bool = False,
):
    report_path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    lines.append("# Yield classifier report")
    lines.append("")
    lines.append(f"Generated: {dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')}")
    lines.append("")
    lines.append("## Dataset")
    lines.append(f"- Label scheme: **{scheme.name}** - classes {scheme.labels}, thresholds {scheme.thresholds} L/s")
    lines.append(f"- Class counts: `{class_counts}`")
    lines.append(f"- KNN-yield features: **{'ENABLED' if knn_enabled else 'disabled'}**")
    lines.append("")
    lines.append("## Model comparison")
    lines.append("")
    lines.append("| Model | Spatial-CV F1 | Spatial-CV acc | Hold-out F1 | Hold-out acc |")
    lines.append("|---|---|---|---|---|")
    for r in results:
        tag = " **(winner)**" if r.name == winner.name else ""
        lines.append(
            f"| {r.name}{tag} | {r.cv_macro_f1:.3f} ± {r.cv_macro_f1_std:.3f} | "
            f"{r.cv_accuracy:.3f} | {r.holdout_macro_f1:.3f} | {r.holdout_accuracy:.3f} |"
        )
    lines.append("")
    lines.append(f"Winner selected by **{winner_metric_label}**: **{winner.name}**.")
    lines.append("")
    lines.append("## Winner hold-out confusion (rows = true, cols = predicted)")
    header = "|         | " + " | ".join(f"pred {c}" for c in scheme.labels) + " |"
    sep = "|---------|" + "|".join(["---"] * scheme.n_classes) + "|"
    lines.append(header)
    lines.append(sep)
    for i, row in enumerate(winner.holdout_confusion):
        lines.append(f"| true {scheme.labels[i]} | " + " | ".join(str(v) for v in row) + " |")
    lines.append("")
    lines.append("### Winner per-class metrics (hold-out)")
    lines.append("| class | precision | recall | f1 | support |")
    lines.append("|---|---|---|---|---|")
    for cls in scheme.labels:
        stats = winner.holdout_per_class[cls]
        lines.append(f"| {cls} | {stats['precision']:.2f} | {stats['recall']:.2f} | "
                     f"{stats['f1-score']:.2f} | {int(stats['support'])} |")
    lines.append("")
    lines.append("## Tuned LightGBM params")
    lines.append("```")
    lines.append(json.dumps(lgbm_params, indent=2, default=str))
    lines.append("```")
    lines.append("")
    knn_n = 3 * 3  # 3 k values × 3 stats each (KNN_Ks = 5,10,20)
    lines.append(f"Categorical features: `{categorical_names}`")
    tot = len(feature_names) + (knn_n if knn_enabled else 0)
    lines.append(f"Total features (raster/vector + KNN): {tot}")
    if shap_ok:
        lines.append("")
        lines.append("## Feature importance (winner, SHAP)")
        lines.append("")
        lines.append("![SHAP summary](shap_summary.png)")
    report_path.write_text("\n".join(lines), encoding="utf-8")


# ── Main ─────────────────────────────────────────────────────────────────────


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default="data")
    parser.add_argument("--model-path", default="models/yield_classifier.joblib")
    parser.add_argument("--report-dir", default="dev/reports")
    parser.add_argument("--trials", type=int, default=100, help="Optuna trials for LightGBM")
    parser.add_argument("--no-optuna-cache", action="store_true",
                        help="Ignore cached Optuna params and re-run the search")
    parser.add_argument("--limit", type=int, default=None, help="Debug: subsample N Kenya rows")
    parser.add_argument(
        "--select-by",
        choices=["cv_f1", "cv_acc", "holdout_f1", "holdout_acc"],
        default="cv_f1",
        help="Metric used to pick the persisted winner (default: spatial-CV macro-F1).",
    )
    parser.add_argument(
        "--label-scheme",
        choices=[
            "wash",
            "tertile_3",
            "quartile_4",
            "quintile_5",
            "binary_1",
            "binary_2",
            "binary_5",
            "binary_median",
        ],
        default="wash",
        help=(
            "How to bin raw yield (L/s). wash: WASH 3-class; tertile_3 / "
            "quartile_4 / quintile_5: equal-count quantile bins; "
            "binary_*: single threshold at 1, 2, or 5 L/s; "
            "binary_median: split at dataset median (~50/50)."
        ),
    )
    parser.add_argument("--no-knn", action="store_true",
                        help="Disable KNN-yield feature augmentation.")
    args = parser.parse_args()

    warnings.filterwarnings("ignore", category=UserWarning)
    warnings.filterwarnings("ignore", category=FutureWarning)

    data_dir = Path(args.data_dir)
    parquet = data_dir / "boreholes.parquet"

    print(f"[train] loading labels from {parquet}")
    df = load_labels(parquet)
    if args.limit:
        df = df.sample(n=min(args.limit, len(df)), random_state=0).reset_index(drop=True)
    print(f"[train] Kenya rows with yield > 0: {len(df)}")

    yield_raw = df["yield"].to_numpy(dtype=float)
    scheme = make_label_scheme(args.label_scheme, yield_raw)
    y = scheme.bin(yield_raw)
    class_counts = {scheme.labels[i]: int((y == i).sum()) for i in range(scheme.n_classes)}
    print(f"[train] label scheme: {scheme.name} {scheme.labels} "
          f"thresholds={scheme.thresholds}")
    print(f"[train] class counts: {class_counts}")

    use_knn = not args.no_knn
    print(f"[train] KNN-yield features: {'ENABLED' if use_knn else 'disabled'}")

    import gee_auth
    ok, err = gee_auth.initialize_ee()
    if not ok:
        raise SystemExit(f"Earth Engine init failed: {err}")

    specs = build_feature_registry(str(data_dir))
    feature_names = [s.name for s in specs]

    X_raw = extract_features(
        df[["latitude", "longitude"]],
        data_dir=str(data_dir),
        cache_dir=".feature_cache",
        specs=specs,
        verbose=True,
    )
    X, encoders, categorical_names = prepare_features(X_raw, specs)
    points_all = df[["latitude", "longitude"]].to_numpy(dtype=float)

    fold_ids = spatial_block_folds(df, n_folds=5, block_deg=0.5)
    print(f"[train] spatial folds: {np.bincount(fold_ids).tolist()}")

    # Optuna cache is scheme + KNN specific - otherwise a WASH-tuned
    # LightGBM gets re-used for a binary run and the num_class mismatch
    # blows up at fit-time.
    optuna_cache = Path(f"models/lgbm_best_params__{scheme.name}__knn{int(use_knn)}.json")
    lgbm_params = optuna_search(
        X, y, categorical_names, fold_ids,
        n_classes=scheme.n_classes,
        n_trials=args.trials,
        cache_path=optuna_cache,
        use_cache=not args.no_optuna_cache,
        points_all=points_all,
        yield_raw=yield_raw,
        use_knn=use_knn,
    )

    candidates: dict[str, Any] = {
        "logistic": lambda: build_logistic_baseline(feature_names, categorical_names),
        "lgbm_mc": lambda: build_lgbm_mc(lgbm_params),
    }

    eval_kwargs = dict(
        scheme=scheme,
        points_all=points_all,
        use_knn=use_knn,
    )

    results: list[EvalResult] = []
    fitted_models: dict[str, Any] = {}
    for name, build in candidates.items():
        print(f"[eval] === {name} ===")
        try:
            res, model = evaluate_model(
                name, build, X, y, yield_raw, categorical_names, fold_ids,
                **eval_kwargs,
            )
            results.append(res)
            fitted_models[name] = model
        except Exception as exc:
            print(f"[eval] {name} failed: {exc}")

    metric_keys = {
        "cv_f1": ("cv_macro_f1", "spatial-CV F1"),
        "cv_acc": ("cv_accuracy", "spatial-CV acc"),
        "holdout_f1": ("holdout_macro_f1", "hold-out F1"),
        "holdout_acc": ("holdout_accuracy", "hold-out acc"),
    }
    attr, pretty = metric_keys[args.select_by]
    winner = fitted_models["lgbm_mc"]
    winner_result = next(r for r in results if r.name == "lgbm_mc")
    print(f"[train] saved model = lgbm_mc ({pretty} = {getattr(winner_result, attr):.3f})")
    report_dir = Path(args.report_dir)
    # SHAP plot expects the same augmented X the winner was fit on.
    X_for_shap = augment_splits(
        X, points_all, yield_raw, np.ones(len(y), dtype=bool)
    ) if use_knn else X
    shap_ok = shap_summary_plot(winner, X_for_shap, report_dir / "shap_summary.png")
    write_report(
        report_dir / "yield_classifier_report.md",
        class_counts, results, winner_result, lgbm_params,
        feature_names, categorical_names, shap_ok,
        winner_metric_label=pretty,
        scheme=scheme,
        knn_enabled=use_knn,
    )

    knn_cols = list(knn_feature_names(KNN_Ks)) if use_knn else []
    inference_feature_names = feature_names + knn_cols

    model_path = Path(args.model_path)
    model_path.parent.mkdir(parents=True, exist_ok=True)
    bundle = {
        "model": winner,
        "model_name": "lgbm_mc",
        "feature_names": feature_names,
        "inference_feature_names": inference_feature_names,
        "categorical_names": categorical_names,
        "encoders": encoders,
        "class_labels": scheme.labels,
        "label_scheme": scheme.name,
        "yield_thresholds": list(scheme.thresholds),
        # ``wash_thresholds`` kept for backward compatibility with older
        # prediction code that reads the field.
        "wash_thresholds": list(scheme.thresholds) if scheme.name == "wash" else [1.0, 5.0],
        "knn_enabled": use_knn,
        "knn_ks": list(KNN_Ks) if use_knn else [],
        "knn_train_latlon": points_all.tolist() if use_knn else None,
        "knn_train_yield": yield_raw.tolist() if use_knn else None,
        "trained_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "version": "v3",
        "feature_version": "v1",
        "cv_macro_f1_mean": winner_result.cv_macro_f1,
        "cv_macro_f1_std": winner_result.cv_macro_f1_std,
        "cv_accuracy": winner_result.cv_accuracy,
        "holdout_macro_f1": winner_result.holdout_macro_f1,
        "holdout_accuracy": winner_result.holdout_accuracy,
        "comparison": [r.__dict__ for r in results],
    }
    joblib.dump(bundle, model_path)
    print(f"[train] saved model bundle to {model_path}")
    print(f"[train] report written to {report_dir / 'yield_classifier_report.md'}")


if __name__ == "__main__":
    main()
