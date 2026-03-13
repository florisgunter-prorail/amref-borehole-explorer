import json
import os

import folium
from folium.plugins import HeatMap
import matplotlib
import numpy as np
import rasterio
from rasterio.io import MemoryFile
from shapely.geometry import shape, mapping
import streamlit as st
from streamlit_folium import st_folium

st.set_page_config(
    page_title="Borehole Explorer",
    page_icon="🗺️",
    layout="wide",
    initial_sidebar_state="expanded",
)

RASTER_GRADIENT = "linear-gradient(to right, #ffffff, #d9d9d9, #bdbdbd, #969696, #636363, #252525)"

st.markdown(
    """
    <style>
        html, body,
        [data-testid="stAppViewContainer"],
        [data-testid="stMain"] {
            height: 100vh !important;
            overflow: hidden !important;
            background: #0f172a;
        }

        .stApp {
            overflow: hidden !important;
        }

        .stApp header, footer, #MainMenu {
            display: none !important;
        }

        [data-testid="stMainBlockContainer"] {
            max-width: 100% !important;
            padding: 0 !important;
            height: 100vh !important;
            overflow: hidden !important;
        }

        [data-testid="stMain"] [data-testid="stVerticalBlock"] {
            gap: 0 !important;
            height: 100vh !important;
        }

        [data-testid="stSidebar"] [data-testid="stVerticalBlock"] {
            height: auto !important;
        }

        [data-testid="stMain"] iframe {
            height: 100vh !important;
            width: 100% !important;
            border: none !important;
            border-radius: 0 !important;
        }

        [data-testid="stSidebar"] {
            background: #1e293b;
            border-right: 1px solid #334155;
            min-width: 350px !important;
            max-width: 350px !important;
            transform: none !important;
        }

        button[data-testid="stSidebarCollapseButton"],
        [data-testid="collapsedControl"],
        [data-testid="stSidebarCollapsedControl"] {
            display: none !important;
        }

        [data-testid="stSidebar"] [data-testid="stImage"] {
            width: 60% !important;
            margin: 1rem auto 0.5rem;
        }

        [data-testid="stSidebar"] p,
        [data-testid="stSidebar"] span,
        [data-testid="stSidebar"] label,
        [data-testid="stSidebar"] small,
        [data-testid="stSidebar"] div,
        [data-testid="stSidebar"] .uploadedFileName,
        [data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] span,
        [data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] div,
        [data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] small,
        [data-testid="stSidebar"] [data-testid="stFileUploaderDropzoneInstructions"] span,
        [data-testid="stSidebar"] [data-testid="stFileUploaderDropzoneInstructions"] div,
        [data-testid="stSidebar"] button[kind="secondary"] {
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

        .sidebar-title {
            font-size: 1.5rem;
            font-weight: 700;
            color: #f8fafc !important;
            margin-bottom: 0.25rem;
            letter-spacing: -0.02em;
        }

        .sidebar-subtitle {
            font-size: 0.85rem;
            color: #cbd5e1 !important;
            margin-bottom: 1.5rem;
        }

        .section-header {
            font-size: 0.7rem;
            font-weight: 600;
            color: #94a3b8 !important;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            margin: 1.5rem 0 0.75rem;
            padding-bottom: 0.5rem;
            border-bottom: 1px solid #475569;
        }

        .layer-name {
            color: #e2e8f0 !important;
            font-weight: 500;
            font-size: 0.9rem;
        }

        .layer-meta {
            color: #94a3b8 !important;
            font-size: 0.75rem;
            margin-top: 0.15rem;
        }

        .empty-state {
            text-align: center;
            padding: 2rem 1rem;
        }

        .empty-state-icon {
            font-size: 2.5rem;
            margin-bottom: 0.5rem;
        }

        .empty-state-text {
            font-size: 0.9rem;
            color: #cbd5e1 !important;
            line-height: 1.5;
        }

        [data-testid="stSidebar"] .stAlert {
            background: rgba(59, 130, 246, 0.08);
            border: 1px solid rgba(59, 130, 246, 0.2);
            border-radius: 10px;
            color: #93c5fd !important;
        }

        .legend-bar {
            height: 10px;
            border-radius: 4px;
            margin-top: 4px;
        }

        .legend-labels {
            display: flex;
            justify-content: space-between;
            font-size: 0.7rem;
            color: #94a3b8 !important;
            margin-top: 2px;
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

KENYA_CENTER = [-5.0, 37.9]
KENYA_ZOOM = 7

if "layers" not in st.session_state:
    st.session_state.layers = {}
else:
    stale = [k for k, v in st.session_state.layers.items() if v.get("type") == "raster" and "rgba" not in v.get("raster", {})]
    for k in stale:
        del st.session_state.layers[k]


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


MAX_RASTER_DIM = 4096


def _process_raster(band_raw, nodata, bounds, h, w):
    """Normalize a raw band array and apply the Greys colormap."""
    band = band_raw.astype(np.float64)

    if nodata is not None:
        mask = band == nodata
    else:
        mask = np.isnan(band)

    valid = band[~mask]
    if valid.size == 0:
        return None

    p2, p98 = float(np.percentile(valid, 2)), float(np.percentile(valid, 98))
    if p98 == p2:
        normalized = np.zeros_like(band)
    else:
        normalized = np.clip((band - p2) / (p98 - p2), 0, 1)

    colormap = matplotlib.colormaps["Greys"]
    rgba = colormap(normalized)
    rgba[mask] = [0, 0, 0, 0]
    rgba_uint8 = (rgba * 255).astype(np.uint8)

    return {
        "rgba": rgba_uint8,
        "bounds": [[bounds.bottom, bounds.left], [bounds.top, bounds.right]],
        "shape": (h, w),
        "vmin": p2,
        "vmax": p98,
    }


def parse_tiff(uploaded_file) -> dict | None:
    """Read a GeoTIFF from an uploaded file."""
    try:
        raw = uploaded_file.getvalue()
        with MemoryFile(raw) as memfile:
            with memfile.open() as dataset:
                bounds = dataset.bounds
                nodata = dataset.nodata
                h, w = dataset.height, dataset.width
                scale = min(1.0, MAX_RASTER_DIM / max(h, w))
                out_h, out_w = max(1, int(h * scale)), max(1, int(w * scale))
                band = dataset.read(1, out_shape=(out_h, out_w), resampling=rasterio.enums.Resampling.average)
        return _process_raster(band, nodata, bounds, h, w)
    except Exception:
        return None


def _is_point_layer(geojson: dict) -> bool:
    features = geojson.get("features", [])
    if not features:
        return False
    return all(
        (f.get("geometry") or {}).get("type") == "Point"
        for f in features
    )


def _is_line_layer(geojson: dict) -> bool:
    features = geojson.get("features", [])
    if not features:
        return False
    return all(
        (f.get("geometry") or {}).get("type") in ("LineString", "MultiLineString")
        for f in features
    )


@st.cache_data
def load_tiff_from_disk(path: str) -> dict | None:
    """Read a GeoTIFF from disk (cached, returns a copy each call)."""
    try:
        with rasterio.open(path) as dataset:
            bounds = dataset.bounds
            nodata = dataset.nodata
            h, w = dataset.height, dataset.width
            scale = min(1.0, MAX_RASTER_DIM / max(h, w))
            out_h, out_w = max(1, int(h * scale)), max(1, int(w * scale))
            band = dataset.read(1, out_shape=(out_h, out_w), resampling=rasterio.enums.Resampling.average)
        return _process_raster(band, nodata, bounds, h, w)
    except Exception:
        return None


@st.cache_data
def load_geojson_from_disk(path: str) -> dict | None:
    """Read a GeoJSON file from disk (cached)."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if data.get("type") not in ("FeatureCollection", "Feature", "GeometryCollection") and "coordinates" not in data:
            return None
        if data.get("type") == "Feature":
            data = {"type": "FeatureCollection", "features": [data]}
        elif "coordinates" in data:
            data = {"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": data, "properties": {}}]}
        return data
    except Exception:
        return None


@st.cache_data
def load_and_simplify_geojson(path: str, tolerance: float = 0.001) -> dict | None:
    """Read a GeoJSON file, simplify geometries to reduce coordinate count."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if data.get("type") not in ("FeatureCollection", "Feature", "GeometryCollection") and "coordinates" not in data:
            return None
        if data.get("type") == "Feature":
            data = {"type": "FeatureCollection", "features": [data]}
        elif "coordinates" in data:
            data = {"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": data, "properties": {}}]}

        simplified = []
        for feature in data.get("features", []):
            geom = feature.get("geometry")
            if geom is None:
                continue
            try:
                shp = shape(geom).simplify(tolerance, preserve_topology=True)
                if not shp.is_empty:
                    simplified.append({
                        "type": "Feature",
                        "geometry": mapping(shp),
                        "properties": feature.get("properties", {}),
                    })
            except Exception:
                simplified.append(feature)

        return {"type": "FeatureCollection", "features": simplified}
    except Exception:
        return None



def format_layer_name(filename: str) -> str:
    name = os.path.splitext(os.path.basename(filename))[0]
    return name.replace("_", " ").replace("-", " ")


def raster_legend_html(vmin: float, vmax: float) -> str:
    return (
        f'<div style="margin: 2px 0 8px 1.75rem;">'
        f'<div class="legend-bar" style="background: {RASTER_GRADIENT};"></div>'
        f'<div class="legend-labels"><span>{vmin:.1f}</span><span>{vmax:.1f}</span></div>'
        f'</div>'
    )


def heatmap_legend_html() -> str:
    gradient = "linear-gradient(to right, rgba(0,0,255,0), #0000ff, #00ff00, #ffff00, #ff0000)"
    return (
        '<div style="margin: 2px 0 8px 1.75rem;">'
        f'<div class="legend-bar" style="background: {gradient};"></div>'
        '<div class="legend-labels"><span>Low</span><span>High</span></div>'
        '</div>'
    )


def _load_vector_base_layer(info: dict) -> dict | None:
    """Load a vector base layer using the appropriate loader."""
    return load_and_simplify_geojson(info["path"])


# ── Discover base data layers ────────────────────────────────────────────────

_APP_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(_APP_DIR, "data")
BASE_LAYERS_INFO = []

if os.path.isdir(DATA_DIR):
    for dirpath, _dirnames, filenames in os.walk(DATA_DIR):
        for fname in sorted(filenames):
            fpath = os.path.join(dirpath, fname)
            fl = fname.lower()
            if fl.endswith((".geojson", ".json")):
                label = os.path.relpath(fpath, DATA_DIR)
                BASE_LAYERS_INFO.append({"file": label, "path": fpath, "type": "vector"})
            elif fl.endswith((".tif", ".tiff")):
                label = os.path.relpath(fpath, DATA_DIR)
                BASE_LAYERS_INFO.append({"file": label, "path": fpath, "type": "raster"})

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
            gdata = _load_vector_base_layer(info)
            if gdata is not None:
                is_point = _is_point_layer(gdata)
                is_line = _is_line_layer(gdata)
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
            is_point = layer.get("type") == "vector" and _is_point_layer(layer["geojson"])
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
    if bdata["type"] == "raster":
        raster = bdata["raster"]
        folium.raster_layers.ImageOverlay(
            image=raster["rgba"],
            bounds=raster["bounds"],
            opacity=0.85,
            name=fname,
        ).add_to(fg)
    else:
        geojson = bdata["geojson"]
        if bdata.get("is_point"):
            if bdata.get("point_mode") == "Points":
                for feature in geojson.get("features", []):
                    geom = feature.get("geometry") or {}
                    coords = geom.get("coordinates", [])
                    if len(coords) >= 2:
                        folium.CircleMarker(
                            location=[coords[1], coords[0]],
                            radius=4,
                            color="#3b82f6",
                            fill=True,
                            fill_color="#3b82f6",
                            fill_opacity=0.7,
                            weight=1,
                        ).add_to(fg)
            else:
                heat_data = []
                for feature in geojson.get("features", []):
                    geom = feature.get("geometry") or {}
                    coords = geom.get("coordinates", [])
                    if len(coords) >= 2:
                        heat_data.append([coords[1], coords[0]])
                if heat_data:
                    HeatMap(
                        heat_data,
                        radius=15,
                        blur=20,
                        max_zoom=13,
                        min_opacity=0.3,
                    ).add_to(fg)
        elif bdata.get("is_line"):
            folium.GeoJson(
                geojson,
                name=fname,
                style_function=lambda _: {
                    "color": "#475569",
                    "weight": 1.5,
                    "opacity": 0.8,
                },
            ).add_to(fg)
        else:
            folium.GeoJson(
                geojson,
                name=fname,
                style_function=lambda _: {
                    "color": "#3b82f6",
                    "weight": 2,
                    "fillColor": "#3b82f6",
                    "fillOpacity": 0.15,
                },
            ).add_to(fg)

for idx, (name, layer) in enumerate(st.session_state.layers.items()):
    if not layer["visible"]:
        continue

    if layer.get("type") == "raster":
        raster = layer["raster"]
        folium.raster_layers.ImageOverlay(
            image=raster["rgba"],
            bounds=raster["bounds"],
            opacity=0.85,
            name=name,
        ).add_to(fg)
    else:
        color = get_layer_color(idx)
        geojson = layer["geojson"]

        if _is_point_layer(geojson):
            if layer.get("point_mode") == "Points":
                for feature in geojson.get("features", []):
                    geom = feature.get("geometry") or {}
                    coords = geom.get("coordinates", [])
                    if len(coords) >= 2:
                        folium.CircleMarker(
                            location=[coords[1], coords[0]],
                            radius=4,
                            color=color["color"],
                            fill=True,
                            fill_color=color["fill"],
                            fill_opacity=0.7,
                            weight=1,
                        ).add_to(fg)
            else:
                heat_data = []
                for feature in geojson.get("features", []):
                    geom = feature.get("geometry") or {}
                    coords = geom.get("coordinates", [])
                    if len(coords) < 2:
                        continue
                    heat_data.append([coords[1], coords[0]])

                HeatMap(
                    heat_data,
                    radius=15,
                    blur=20,
                    max_zoom=13,
                    min_opacity=0.3,
                ).add_to(fg)
        else:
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
            ).add_to(fg)

if show_roads:
    folium.TileLayer(
        tiles="https://tiles.stadiamaps.com/tiles/stamen_toner_lines/{z}/{x}/{y}{r}.png",
        attr="Stamen Toner Lines via Stadia Maps",
        name="Roads",
        overlay=True,
        control=False,
    ).add_to(m)

    map_name = m.get_name()
    m.get_root().html.add_child(folium.Element(
        "{% raw %}"
        "<script>"
        "  (function() {"
        "    var m = " + map_name + ";"
        "    m.createPane('roads');"
        "    m.getPane('roads').style.zIndex = 450;"
        "    m.eachLayer(function(l) {"
        "      if (l._url && l._url.indexOf('toner_lines') !== -1) {"
        "        l.options.pane = 'roads';"
        "        l.remove();"
        "        l.addTo(m);"
        "      }"
        "    });"
        "  })();"
        "</script>"
        "<style>"
        "  .leaflet-roads-pane img {"
        "    filter: drop-shadow(0 0 1px #000) drop-shadow(0 0 1px #000);"
        "  }"
        "</style>"
        "{% endraw %}"
    ))

map_key_parts = sorted(base_layer_data.keys())
map_key_parts += [f"{k}:{v.get('point_mode','')}" for k, v in base_layer_data.items()]
map_key_parts += [name for name, layer in st.session_state.layers.items() if layer["visible"]]
map_key_parts.append(str(show_roads))
map_key = "map_" + "_".join(map_key_parts)

st_folium(
    m,
    feature_group_to_add=fg,
    width="100%",
    height=2000,
    returned_objects=[],
    key=map_key,
)
