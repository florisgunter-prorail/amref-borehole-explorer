"""Load and render borehole yield observations from the local parquet bundle."""
from __future__ import annotations

import os

import folium
import pandas as pd
import streamlit as st

from constants import YIELD_BIN_COLORS, YIELD_BIN_LABELS, YIELD_BINS


@st.cache_data(show_spinner=False)
def load_boreholes(path: str, country: str | None = None) -> pd.DataFrame:
    """Load the borehole parquet file, optionally filtered to a single country.

    Returns an empty DataFrame when the file is missing or unreadable so the
    rest of the app can keep rendering.
    """
    if not os.path.isfile(path):
        return pd.DataFrame()

    try:
        df = pd.read_parquet(path)
    except Exception:
        return pd.DataFrame()

    required = {"latitude", "longitude", "yield"}
    if not required.issubset(df.columns):
        return pd.DataFrame()

    df = df.dropna(subset=["latitude", "longitude", "yield"])

    if country is not None and "country" in df.columns:
        df = df[df["country"].astype(str).str.casefold() == country.casefold()]

    return df.reset_index(drop=True)


def _yield_bin_index(value: float) -> int:
    for idx, threshold in enumerate(YIELD_BINS[1:]):
        if value < threshold:
            return idx
    return len(YIELD_BIN_LABELS) - 1


def yield_color(value: float) -> str:
    return YIELD_BIN_COLORS[_yield_bin_index(value)]


def yield_label(value: float) -> str:
    return YIELD_BIN_LABELS[_yield_bin_index(value)]


def _marker_radius(value: float) -> float:
    """Scale marker radius gently so dense clusters remain legible at country scale."""
    if value <= 1:
        return 3.5
    if value <= 3:
        return 4.5
    if value <= 10:
        return 5.5
    if value <= 20:
        return 6.5
    return 7.5


def add_borehole_layer(
    map_obj: folium.Map,
    df: pd.DataFrame,
    *,
    name: str = "Borehole yield",
    show: bool = True,
) -> int:
    """Add yield-classified borehole points to ``map_obj``.

    Returns the number of points drawn, which is useful for sidebar summaries.
    """
    if df.empty:
        return 0

    group = folium.FeatureGroup(name=name, show=show)

    records = df.to_dict("records")
    for record in records:
        lat = record.get("latitude")
        lon = record.get("longitude")
        value = record.get("yield")
        if lat is None or lon is None or value is None:
            continue

        site = record.get("site_name") or "Borehole"
        country = record.get("country") or ""
        tooltip = folium.Tooltip(
            (
                f"<b>{site}</b><br>"
                f"{country}<br>"
                f"Yield: {float(value):.2f} m³/h"
            )
        )

        folium.CircleMarker(
            location=[float(lat), float(lon)],
            radius=_marker_radius(float(value)),
            color="#111827",
            weight=0.7,
            fill=True,
            fill_color=yield_color(float(value)),
            fill_opacity=0.85,
            tooltip=tooltip,
        ).add_to(group)

    group.add_to(map_obj)
    return len(records)
