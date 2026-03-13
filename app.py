import json

import folium
import streamlit as st
from streamlit_folium import st_folium

st.set_page_config(
    page_title="Borehole Explorer",
    page_icon="🗺️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
        [data-testid="stAppViewContainer"] {
            background: #0f172a;
        }

        [data-testid="stMainBlockContainer"] {
            max-width: 100%;
            padding: 0;
        }

        [data-testid="stSidebar"] {
            background: #1e293b;
            border-right: 1px solid #334155;
        }

        [data-testid="stSidebar"] [data-testid="stMarkdown"] p,
        [data-testid="stSidebar"] [data-testid="stMarkdown"] span,
        [data-testid="stSidebar"] label {
            color: #e2e8f0 !important;
        }

        [data-testid="stSidebar"] .stFileUploader {
            background: #0f172a;
            border: 2px dashed #475569;
            border-radius: 12px;
            padding: 1rem;
            transition: border-color 0.2s;
        }

        [data-testid="stSidebar"] .stFileUploader:hover {
            border-color: #60a5fa;
        }

        [data-testid="stSidebar"] .stCheckbox label span {
            color: #cbd5e1 !important;
        }

        .sidebar-title {
            font-size: 1.5rem;
            font-weight: 700;
            color: #f8fafc;
            margin-bottom: 0.25rem;
            letter-spacing: -0.02em;
        }

        .sidebar-subtitle {
            font-size: 0.85rem;
            color: #94a3b8;
            margin-bottom: 1.5rem;
        }

        .section-header {
            font-size: 0.7rem;
            font-weight: 600;
            color: #64748b;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            margin: 1.5rem 0 0.75rem;
            padding-bottom: 0.5rem;
            border-bottom: 1px solid #334155;
        }

        .layer-card {
            background: #0f172a;
            border: 1px solid #334155;
            border-radius: 10px;
            padding: 0.75rem 1rem;
            margin-bottom: 0.5rem;
            transition: border-color 0.15s;
        }

        .layer-card:hover {
            border-color: #475569;
        }

        .layer-name {
            color: #e2e8f0;
            font-weight: 500;
            font-size: 0.9rem;
        }

        .layer-meta {
            color: #64748b;
            font-size: 0.75rem;
            margin-top: 0.15rem;
        }

        .empty-state {
            text-align: center;
            padding: 2rem 1rem;
            color: #475569;
        }

        .empty-state-icon {
            font-size: 2.5rem;
            margin-bottom: 0.5rem;
        }

        .empty-state-text {
            font-size: 0.9rem;
            color: #64748b;
            line-height: 1.5;
        }

        [data-testid="stSidebar"] .stAlert {
            background: rgba(59, 130, 246, 0.08);
            border: 1px solid rgba(59, 130, 246, 0.2);
            border-radius: 10px;
            color: #93c5fd;
        }

        .stApp header {
            display: none;
        }

        iframe {
            border-radius: 0 !important;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

LAYER_COLORS = [
    {"color": "#3b82f6", "fill": "#3b82f6"},
    {"color": "#10b981", "fill": "#10b981"},
    {"color": "#f59e0b", "fill": "#f59e0b"},
    {"color": "#ef4444", "fill": "#ef4444"},
    {"color": "#8b5cf6", "fill": "#8b5cf6"},
    {"color": "#ec4899", "fill": "#ec4899"},
    {"color": "#06b6d4", "fill": "#06b6d4"},
    {"color": "#84cc16", "fill": "#84cc16"},
]

if "layers" not in st.session_state:
    st.session_state.layers = {}


def parse_geojson(uploaded_file) -> dict | None:
    try:
        content = uploaded_file.getvalue().decode("utf-8")
        data = json.loads(content)
        if data.get("type") not in ("FeatureCollection", "Feature", "GeometryCollection") and "coordinates" not in data:
            return None
        if data.get("type") == "Feature":
            data = {"type": "FeatureCollection", "features": [data]}
        elif "coordinates" in data:
            data = {"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": data, "properties": {}}]}
        return data
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None


def count_features(geojson: dict) -> int:
    return len(geojson.get("features", []))


def get_layer_color(index: int) -> dict:
    return LAYER_COLORS[index % len(LAYER_COLORS)]


# ── Sidebar ──────────────────────────────────────────────────────────────────

st.sidebar.markdown('<div class="sidebar-title">Borehole Explorer</div>', unsafe_allow_html=True)
st.sidebar.markdown('<div class="sidebar-subtitle">Upload and visualize GeoJSON layers</div>', unsafe_allow_html=True)

st.sidebar.markdown('<div class="section-header">Upload Layers</div>', unsafe_allow_html=True)

uploaded_files = st.sidebar.file_uploader(
    "Drop GeoJSON files here",
    type=["geojson", "json"],
    accept_multiple_files=True,
    label_visibility="collapsed",
)

for uploaded_file in uploaded_files or []:
    name = uploaded_file.name
    if name not in st.session_state.layers:
        geojson = parse_geojson(uploaded_file)
        if geojson is not None:
            st.session_state.layers[name] = {
                "geojson": geojson,
                "visible": True,
                "feature_count": count_features(geojson),
            }

removed = [name for name in st.session_state.layers if name not in [f.name for f in (uploaded_files or [])]]
for name in removed:
    del st.session_state.layers[name]

if st.session_state.layers:
    st.sidebar.markdown('<div class="section-header">Layers</div>', unsafe_allow_html=True)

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
            display_name = name.replace(".geojson", "").replace(".json", "").replace("_", " ").replace("-", " ")
            st.markdown(
                f'{dot} <span class="layer-name">{display_name}</span>'
                f'<div class="layer-meta">{layer["feature_count"]} feature{"s" if layer["feature_count"] != 1 else ""}</div>',
                unsafe_allow_html=True,
            )
else:
    st.sidebar.markdown(
        '<div class="empty-state">'
        '<div class="empty-state-icon">📂</div>'
        '<div class="empty-state-text">No layers yet.<br>Upload a GeoJSON file to get started.</div>'
        '</div>',
        unsafe_allow_html=True,
    )

# ── Map ──────────────────────────────────────────────────────────────────────

def _extract_bounds(coords, bounds_list):
    if not coords:
        return
    if isinstance(coords[0], (int, float)):
        if len(coords) >= 2:
            bounds_list.append([coords[1], coords[0]])
        return
    for part in coords:
        _extract_bounds(part, bounds_list)


m = folium.Map(
    location=[0.0236, 37.9062],
    zoom_start=6,
    tiles="CartoDB dark_matter",
)

all_bounds = []

for idx, (name, layer) in enumerate(st.session_state.layers.items()):
    if not layer["visible"]:
        continue

    color = get_layer_color(idx)
    geojson = layer["geojson"]

    folium.GeoJson(
        geojson,
        name=name,
        style_function=lambda _, c=color: {
            "color": c["color"],
            "weight": 2,
            "fillColor": c["fill"],
            "fillOpacity": 0.15,
        },
        marker_kwds={"radius": 6},
    ).add_to(m)

    for feature in geojson.get("features", []):
        geom = feature.get("geometry") or {}
        coords = geom.get("coordinates", [])
        _extract_bounds(coords, all_bounds)

if all_bounds:
    lats = [b[0] for b in all_bounds]
    lons = [b[1] for b in all_bounds]
    m.fit_bounds([[min(lats), min(lons)], [max(lats), max(lons)]])

st_folium(m, use_container_width=True, height=1000, returned_objects=[])
