import os

import folium
import streamlit as st
from streamlit_folium import st_folium

from constants import (
    HEATMAP_LEGEND_GRADIENT,
    KENYA_CENTER,
    KENYA_ZOOM,
    LEGEND_BAR_STYLE,
    LEGEND_CONTAINER_STYLE,
    LEGEND_LABELS_STYLE,
    RASTER_LEGEND_GRADIENT,
)
from geojson_utils import (
    discover_base_layers,
    format_layer_name,
    is_line_layer,
    is_point_layer,
    load_vector_base_layer,
    parse_geojson,
)
from map_utils import (
    add_base_layer_to_map,
    add_roads_layer,
    add_uploaded_layer_to_map,
    build_map_key,
    get_layer_color,
    style_layer_control,
)
from raster_utils import load_tiff_from_disk, parse_tiff
from state import initialize_layer_state
from ui_helpers import apply_global_styles, configure_page

configure_page()
apply_global_styles()
initialize_layer_state()

_APP_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(_APP_DIR, "data")
BASE_LAYERS_INFO = discover_base_layers(DATA_DIR)


def load_base_layer(info: dict) -> dict | None:
    if info["type"] == "raster":
        raster_data = load_tiff_from_disk(info["path"])
        if raster_data is None:
            return None
        return {"type": "raster", "raster": raster_data}
    else:
        geojson_data = load_vector_base_layer(info)
        if geojson_data is None:
            return None
        return {
            "type": "vector",
            "geojson": geojson_data,
            "is_point": is_point_layer(geojson_data),
            "is_line": is_line_layer(geojson_data),
        }


def raster_legend_html(vmin: float, vmax: float) -> str:
    return (
        f'<div style="{LEGEND_CONTAINER_STYLE}">'
        f'<div style="{LEGEND_BAR_STYLE} background: {RASTER_LEGEND_GRADIENT};"></div>'
        f'<div style="{LEGEND_LABELS_STYLE}">'
        f'<span>{vmin:.1f}</span><span>{vmax:.1f}</span>'
        "</div></div>"
    )


def heatmap_legend_html() -> str:
    return (
        f'<div style="{LEGEND_CONTAINER_STYLE}">'
        f'<div style="{LEGEND_BAR_STYLE} background: {HEATMAP_LEGEND_GRADIENT};"></div>'
        f'<div style="{LEGEND_LABELS_STYLE}">'
        '<span>Low</span><span>High</span>'
        "</div></div>"
    )


def _merge_leaflet_bounds(bounds_list: list[list[list[float]]]) -> list[list[float]] | None:
    if not bounds_list:
        return None

    south = min(b[0][0] for b in bounds_list)
    west = min(b[0][1] for b in bounds_list)
    north = max(b[1][0] for b in bounds_list)
    east = max(b[1][1] for b in bounds_list)
    return [[south, west], [north, east]]

# ── Sidebar ──────────────────────────────────────────────────────────────────

st.sidebar.markdown('<div class="sidebar-title">Borehole Explorer</div>', unsafe_allow_html=True)
st.sidebar.markdown('<div class="sidebar-subtitle">Upload and visualize geospatial layers</div>', unsafe_allow_html=True)

st.sidebar.markdown('<div class="section-header">Base Layers</div>', unsafe_allow_html=True)

base_layer_data = {}
for info in BASE_LAYERS_INFO:
    layer_data = load_base_layer(info)
    if layer_data is None:
        continue

    display_name = format_layer_name(info["file"])
    base_layer_data[info["file"]] = layer_data
    st.sidebar.markdown(
        f'<span class="layer-name">{display_name}</span>',
        unsafe_allow_html=True,
    )
    if layer_data["type"] == "raster":
        raster = layer_data["raster"]
        st.sidebar.markdown(raster_legend_html(raster["vmin"], raster["vmax"]), unsafe_allow_html=True)
    elif layer_data.get("is_point"):
        st.sidebar.markdown(heatmap_legend_html(), unsafe_allow_html=True)

st.sidebar.markdown('<div class="section-header">Upload Layers</div>', unsafe_allow_html=True)

uploaded_files = st.sidebar.file_uploader(
    "Drop GeoJSON / TIFF files here",
    type=["geojson", "json", "tif", "tiff"],
    accept_multiple_files=True,
    label_visibility="collapsed",
)

for uploaded_file in uploaded_files or []:
    name = uploaded_file.name
    if name not in st.session_state.layers:
        if name.lower().endswith((".tif", ".tiff")):
            tiff_data = parse_tiff(uploaded_file)
            if tiff_data is not None:
                st.session_state.layers[name] = {
                    "type": "raster",
                    "raster": tiff_data,
                }
        else:
            geojson = parse_geojson(uploaded_file)
            if geojson is not None:
                st.session_state.layers[name] = {
                    "type": "vector",
                    "geojson": geojson,
                    "is_point": is_point_layer(geojson),
                    "is_line": is_line_layer(geojson),
                }

uploaded_names = {f.name for f in (uploaded_files or [])}
removed = [name for name in st.session_state.layers if name not in uploaded_names]
for name in removed:
    del st.session_state.layers[name]

if st.session_state.layers:
    st.sidebar.markdown('<div class="section-header">Uploaded Layers</div>', unsafe_allow_html=True)

    for idx, (name, layer) in enumerate(st.session_state.layers.items()):
        color = get_layer_color(idx)
        dot = f'<span style="color:{color["color"]}; font-size:1.2rem; vertical-align:middle;">●</span>'
        display_name = format_layer_name(name)
        st.sidebar.markdown(
            f'{dot} <span class="layer-name">{display_name}</span>',
            unsafe_allow_html=True,
        )
else:
    st.sidebar.markdown(
        '<div class="empty-state">'
        '<div class="empty-state-icon">📂</div>'
        '<div class="empty-state-text">No layers yet.<br>Upload a GeoJSON or TIFF file to get started.</div>'
        '</div>',
        unsafe_allow_html=True,
    )

st.sidebar.markdown(
    '<div style="border-top: 1px solid #475569; margin-top: 2rem; padding-top: 0.5rem;"></div>',
    unsafe_allow_html=True,
)
st.sidebar.image(os.path.join(_APP_DIR, "img", "amref_logo.png"))

# ── Map ──────────────────────────────────────────────────────────────────────

m = folium.Map(
    location=KENYA_CENTER,
    zoom_start=KENYA_ZOOM,
    tiles=None,
)

folium.TileLayer("CartoDB positron", control=False).add_to(m)

for fname, bdata in base_layer_data.items():
    add_base_layer_to_map(m, format_layer_name(fname), bdata)

for idx, (name, layer) in enumerate(st.session_state.layers.items()):
    add_uploaded_layer_to_map(m, idx, format_layer_name(name), layer)

uploaded_raster_bounds = [
    layer["raster"]["bounds"]
    for layer in st.session_state.layers.values()
    if layer.get("type") == "raster" and layer.get("raster", {}).get("bounds")
]
fit_bounds = _merge_leaflet_bounds(uploaded_raster_bounds)
if fit_bounds is not None:
    m.fit_bounds(fit_bounds)

add_roads_layer(m)
style_layer_control(m)
folium.LayerControl(collapsed=True).add_to(m)

map_key = build_map_key(base_layer_data, st.session_state.layers)

st_folium(
    m,
    width="100%",
    height=2000,
    returned_objects=[],
    key=map_key,
)
