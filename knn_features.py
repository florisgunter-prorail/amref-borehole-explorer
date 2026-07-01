"""K-nearest-neighbour yield features for boreholes.

Borehole yield is strongly spatially auto-correlated: the yield of the closest
already-drilled wells is one of the most informative signals you can give a
classifier, yet the fixed raster / vector features in :mod:`features` can't see
it. This module builds KNN-aggregate features against a *training* set of
boreholes so the classifier can use them explicitly.

The distance metric is haversine on (lat, lon) in radians, produced via
:class:`sklearn.neighbors.BallTree`. All distances are reported in kilometres.

Feature list, for each ``k`` in ``ks``:

    ``knn{k}_mean_logyield``
        Mean of ``log1p(yield)`` across the k nearest training boreholes.
    ``knn{k}_std_logyield``
        Std of ``log1p(yield)`` across the k nearest training boreholes
        (a local-heterogeneity proxy).
    ``knn{k}_dist_km``
        Distance to the k-th nearest training borehole in km (a
        data-density / "how far into the unknown are we" proxy).

``leave_self_out=True`` skips each query point's exact match in the tree,
which is what you want when the query set and the training set are literally
the same rows (e.g. when computing features for the training set itself).
"""
from __future__ import annotations

from typing import Iterable

import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree

EARTH_RADIUS_KM = 6371.0

KNN_Ks = (5, 10, 20)


def _latlon_to_radians(latlon: np.ndarray) -> np.ndarray:
    return np.deg2rad(np.asarray(latlon, dtype=float))


def feature_names(ks: Iterable[int] = KNN_Ks) -> list[str]:
    names: list[str] = []
    for k in ks:
        names.extend([
            f"knn{k}_mean_logyield",
            f"knn{k}_std_logyield",
            f"knn{k}_dist_km",
        ])
    return names


def knn_yield_features(
    query_points: np.ndarray,
    train_points: np.ndarray,
    train_yields: np.ndarray,
    ks: Iterable[int] = KNN_Ks,
    *,
    leave_self_out: bool = False,
) -> pd.DataFrame:
    """Compute KNN-yield features for ``query_points`` against ``train_points``.

    Parameters
    ----------
    query_points
        ``(n_query, 2)`` array of (lat, lon) in degrees.
    train_points
        ``(n_train, 2)`` array of (lat, lon) in degrees for the reference set.
    train_yields
        ``(n_train,)`` raw yield in L/s. ``log1p`` is applied internally.
    ks
        Neighbour counts to compute features for.
    leave_self_out
        If ``True``, drop the first (nearest) neighbour from each query -
        use when query and training sets are literally the same rows.
    """
    query_points = np.asarray(query_points, dtype=float)
    train_points = np.asarray(train_points, dtype=float)
    train_yields = np.asarray(train_yields, dtype=float)

    if train_points.shape[0] == 0:
        # Degenerate case - return NaNs of the right shape.
        empty = {name: np.full(len(query_points), np.nan) for name in feature_names(ks)}
        return pd.DataFrame(empty, index=np.arange(len(query_points)))

    ks_list = list(ks)
    max_k = max(ks_list) + (1 if leave_self_out else 0)
    max_k = min(max_k, train_points.shape[0])

    tree = BallTree(_latlon_to_radians(train_points), metric="haversine")
    dist_rad, idx = tree.query(_latlon_to_radians(query_points), k=max_k)

    if leave_self_out:
        dist_rad = dist_rad[:, 1:]
        idx = idx[:, 1:]
    dist_km = dist_rad * EARTH_RADIUS_KM

    y_log = np.log1p(train_yields)
    neighbour_logy = y_log[idx]  # (n_query, available_k)

    out: dict[str, np.ndarray] = {}
    for k in ks_list:
        kk = min(k, neighbour_logy.shape[1])
        sub = neighbour_logy[:, :kk]
        out[f"knn{k}_mean_logyield"] = sub.mean(axis=1)
        out[f"knn{k}_std_logyield"] = sub.std(axis=1) if kk > 1 else np.zeros(len(sub))
        out[f"knn{k}_dist_km"] = dist_km[:, kk - 1] if kk <= dist_km.shape[1] else np.full(
            len(query_points), np.nan
        )

    return pd.DataFrame(out, index=np.arange(len(query_points)))


def augment_splits(
    X: pd.DataFrame,
    points_latlon: np.ndarray,
    yield_raw: np.ndarray,
    train_mask: np.ndarray,
    ks: Iterable[int] = KNN_Ks,
) -> pd.DataFrame:
    """Return a copy of ``X`` with leak-safe KNN features appended.

    Training rows receive leave-one-out KNN features (neighbours come from
    ``train_mask`` but never include the row itself). Validation rows receive
    standard KNN features against the training rows only. This is the
    contract required by spatial CV and by stratified hold-out to avoid
    label leakage.
    """
    points_latlon = np.asarray(points_latlon, dtype=float)
    yield_raw = np.asarray(yield_raw, dtype=float)
    train_mask = np.asarray(train_mask, dtype=bool)
    val_mask = ~train_mask

    train_points = points_latlon[train_mask]
    train_yields = yield_raw[train_mask]

    # Training rows: LOO within train.
    knn_train = knn_yield_features(
        query_points=train_points,
        train_points=train_points,
        train_yields=train_yields,
        ks=ks,
        leave_self_out=True,
    )

    # Validation rows: plain query against train.
    if val_mask.any():
        knn_val = knn_yield_features(
            query_points=points_latlon[val_mask],
            train_points=train_points,
            train_yields=train_yields,
            ks=ks,
            leave_self_out=False,
        )
    else:
        knn_val = pd.DataFrame(columns=feature_names(ks))

    cols = feature_names(ks)
    full = pd.DataFrame(
        np.full((len(points_latlon), len(cols)), np.nan, dtype=float),
        columns=cols,
    )
    full.loc[train_mask] = knn_train.values
    if val_mask.any():
        full.loc[val_mask] = knn_val.values

    X_aug = pd.concat(
        [X.reset_index(drop=True), full.reset_index(drop=True)],
        axis=1,
    )
    return X_aug
