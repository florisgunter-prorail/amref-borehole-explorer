import os

import folium
import streamlit as st
from streamlit_folium import st_folium

from constants import KENYA_CENTER, KENYA_ZOOM
from geojson_utils import (
    count_features,
    discover_base_layers,
    format_layer_name,
    is_line_layer,
    is_point_layer,
    load_vector_base_layer,
    parse_geojson,
)
from map_utils import (
    add_base_layer_to_group,
    add_roads_layer,
    add_uploaded_layer_to_group,
    build_map_key,
    get_layer_color,
)
from raster_utils import load_tiff_from_disk, parse_tiff
from state import initialize_layer_state
from ui_helpers import apply_global_styles, configure_page, heatmap_legend_html, raster_legend_html

configure_page()
apply_global_styles()
initialize_layer_state()

_APP_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(_APP_DIR, "data")
BASE_LAYERS_INFO = discover_base_layers(DATA_DIR)

# ── Sidebar ──────────────────────────────────────────────────────────────────

st.sidebar.markdown('<div class="sidebar-title">Borehole Explorer</div>', unsafe_allow_html=True)
st.sidebar.markdown('<div class="sidebar-subtitle">Upload and visualize geospatial layers</div>', unsafe_allow_html=True)

st.sidebar.markdown('<div class="section-header">Base Layers</div>', unsafe_allow_html=True)

show_roads = st.sidebar.checkbox("Roads", value=False, key="show_roads")

base_layer_data = {}
for info in BASE_LAYERS_INFO:
    display_name = format_layer_name(info["file"])
    key = f"base_{info['file']}"
    visible = st.sidebar.checkbox(display_name, value=False, key=key)

    if visible:
        if info["type"] == "raster":
            rdata = load_tiff_from_disk(info["path"])
            if rdata is not None:
                base_layer_data[info["file"]] = {"type": "raster", "raster": rdata}
                st.sidebar.markdown(raster_legend_html(rdata["vmin"], rdata["vmax"]), unsafe_allow_html=True)
        else:
            gdata = load_vector_base_layer(info)
            if gdata is not None:
                is_point = is_point_layer(gdata)
                is_line = is_line_layer(gdata)
                point_mode = "Heatmap"
                if is_point:
                    point_mode = st.sidebar.radio(
                        "Display as",
                        ["Heatmap", "Points"],
                        key=f"mode_{info['file']}",
                        horizontal=True,
                        label_visibility="collapsed",
                    )
                base_layer_data[info["file"]] = {
                    "type": "vector", "geojson": gdata,
                    "is_point": is_point, "is_line": is_line,
                    "point_mode": point_mode,
                }
                if is_point and point_mode == "Heatmap":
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
                    "visible": True,
                }
        else:
            geojson = parse_geojson(uploaded_file)
            if geojson is not None:
                st.session_state.layers[name] = {
                    "type": "vector",
                    "geojson": geojson,
                    "visible": True,
                    "feature_count": count_features(geojson),
                }

removed = [name for name in st.session_state.layers if name not in [f.name for f in (uploaded_files or [])]]
for name in removed:
    del st.session_state.layers[name]

if st.session_state.layers:
    st.sidebar.markdown('<div class="section-header">Uploaded Layers</div>', unsafe_allow_html=True)

    for idx, (name, layer) in enumerate(st.session_state.layers.items()):
        color = get_layer_color(idx)
        col_toggle, col_label = st.sidebar.columns([0.15, 0.85])
        with col_toggle:
            visible = st.checkbox(
                "toggle",
                value=layer["visible"],
                key=f"vis_{name}",
                label_visibility="collapsed",
            )
            st.session_state.layers[name]["visible"] = visible

        with col_label:
            dot = f'<span style="color:{color["color"]}; font-size:1.2rem; vertical-align:middle;">●</span>'
            display_name = format_layer_name(name)
            if layer.get("type") == "raster":
                raster = layer["raster"]
                meta = f'{raster["shape"][0]}×{raster["shape"][1]} px'
            else:
                fc = layer["feature_count"]
                meta = f'{fc} feature{"s" if fc != 1 else ""}'
            st.markdown(
                f'{dot} <span class="layer-name">{display_name}</span>'
                f'<div class="layer-meta">{meta}</div>',
                unsafe_allow_html=True,
            )

        if visible:
            is_point = layer.get("type") == "vector" and is_point_layer(layer["geojson"])
            if is_point:
                point_mode = st.sidebar.radio(
                    "Display as",
                    ["Heatmap", "Points"],
                    key=f"mode_{name}",
                    horizontal=True,
                    label_visibility="collapsed",
                )
                st.session_state.layers[name]["point_mode"] = point_mode
                if point_mode == "Heatmap":
                    st.sidebar.markdown(heatmap_legend_html(), unsafe_allow_html=True)
            elif layer.get("type") == "raster":
                raster = layer["raster"]
                st.sidebar.markdown(raster_legend_html(raster["vmin"], raster["vmax"]), unsafe_allow_html=True)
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
    tiles="CartoDB positron",
)

fg = folium.FeatureGroup(name="data_layers")

for fname, bdata in base_layer_data.items():
    add_base_layer_to_group(fg, fname, bdata)

for idx, (name, layer) in enumerate(st.session_state.layers.items()):
    if not layer["visible"]:
        continue

    add_uploaded_layer_to_group(fg, idx, name, layer)

if show_roads:
    add_roads_layer(m)

map_key = build_map_key(base_layer_data, st.session_state.layers, show_roads)

st_folium(
    m,
    feature_group_to_add=fg,
    width="100%",
    height=2000,
    returned_objects=[],
    key=map_key,
)
