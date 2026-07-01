import os

import folium
import streamlit as st
from streamlit_folium import st_folium

from borehole_utils import add_borehole_layer, load_boreholes
from constants import (
    KENYA_CENTER,
    KENYA_COUNTRY_NAME,
    KENYA_ZOOM,
    LEGEND_BAR_STYLE,
    LEGEND_CONTAINER_STYLE,
    LEGEND_LABELS_STYLE,
    YIELD_BIN_COLORS,
    YIELD_BINS,
)
import gee_cache
from gee_auth import initialize_ee, resolve_project
from gee_utils import add_ee_tile_layer
from geojson_utils import (
    format_layer_name,
    is_line_layer,
    is_point_layer,
    load_and_simplify_geojson,
    parse_geojson,
)
from layer_catalog import LayerSpec, build_catalog, group_catalog
from map_utils import (
    add_catalog_raster,
    add_catalog_vector,
    add_roads_layer,
    add_uploaded_layer_to_map,
    get_layer_color,
    style_layer_control,
)
from prediction import load_model, model_status, predict_point
from raster_utils import load_tiff_from_disk, parse_tiff
from state import initialize_layer_state
from ui_helpers import apply_global_styles, configure_page

configure_page()
apply_global_styles()
initialize_layer_state()

_APP_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(_APP_DIR, "data")

CATALOG = build_catalog(DATA_DIR)
GROUPED_CATALOG = group_catalog(CATALOG)
GEE_READY, GEE_ERROR = initialize_ee()
GEE_PROJECT = resolve_project() if GEE_READY else None


# ── Legend helpers ───────────────────────────────────────────────────────────


def _gradient_legend_html(palette: list[str], labels: list[str]) -> str:
    gradient = "linear-gradient(to right, " + ", ".join(palette) + ")"
    left = labels[0] if labels else ""
    right = labels[-1] if labels else ""
    return (
        f'<div style="{LEGEND_CONTAINER_STYLE}">'
        f'<div style="{LEGEND_BAR_STYLE} background: {gradient};"></div>'
        f'<div style="{LEGEND_LABELS_STYLE}">'
        f'<span>{left}</span><span>{right}</span>'
        "</div></div>"
    )


def _categorical_legend_html(palette: list[str], labels: list[str]) -> str:
    if not palette:
        return ""
    rows = []
    for color, label in zip(palette, labels):
        rows.append(
            '<div style="display:flex; align-items:center; gap:0.5rem; margin:0.1rem 0;">'
            f'<span style="display:inline-block; width:12px; height:12px; border-radius:3px;'
            f' background:{color}; border:1px solid rgba(15,23,42,0.25);"></span>'
            f'<span style="font-size:0.72rem; color:#cbd5e1;">{label}</span>'
            "</div>"
        )
    return (
        f'<div style="margin: 4px 0 6px 0;">' + "".join(rows) + "</div>"
    )


def _yield_legend_html() -> str:
    e = YIELD_BINS
    m3h_labels = [
        f"< {e[1]:g}",
        f"{e[1]:g} – {e[2]:g}",
        f"{e[2]:g} – {e[3]:g}",
        f"{e[3]:g} – {e[4]:g}",
        f"{e[4]:g} – {e[5]:g}",
        f"> {e[5]:g}",
    ]
    return _categorical_legend_html(
        YIELD_BIN_COLORS,
        [f"{lab} m³/h" for lab in m3h_labels],
    )


def _swatch_strip_html(palette: list[str], caption: str) -> str:
    if not palette:
        return ""
    squares = "".join(
        f'<span style="flex:1; height:8px; background:{c};"></span>' for c in palette
    )
    return (
        f'<div style="{LEGEND_CONTAINER_STYLE}">'
        f'<div style="display:flex; gap:1px; border-radius:3px; overflow:hidden;">{squares}</div>'
        f'<div style="font-size:0.68rem; color:#94a3b8; margin-top:3px;">{caption}</div>'
        "</div>"
    )


def _render_legend(spec: LayerSpec) -> str:
    if spec.source == "boreholes":
        return _yield_legend_html()
    if spec.source == "local_vector" and spec.palette:
        return _swatch_strip_html(spec.palette, "class colours")
    if spec.palette and spec.categorical and spec.legend_labels:
        return _categorical_legend_html(spec.palette, spec.legend_labels)
    if spec.palette and spec.categorical:
        return _swatch_strip_html(spec.palette, "class colours")
    if spec.palette and spec.legend_labels:
        return _gradient_legend_html(spec.palette, spec.legend_labels)
    if spec.palette:
        return _swatch_strip_html(spec.palette, "")
    return ""


# ── Map rendering ────────────────────────────────────────────────────────────


def _render_catalog_layer(m: folium.Map, spec: LayerSpec) -> bool:
    """Add a single catalog layer to the map. Returns True on success."""
    if spec.source == "boreholes":
        df = load_boreholes(spec.path or "", country=KENYA_COUNTRY_NAME)
        if df.empty:
            return False
        add_borehole_layer(m, df, name=spec.name, show=spec.show_by_default)
        return True

    if spec.source == "local_vector":
        if not spec.path or not os.path.isfile(spec.path):
            return False
        geojson = load_and_simplify_geojson(spec.path)
        if geojson is None:
            return False
        add_catalog_vector(m, spec, geojson)
        return True

    if spec.source == "local_raster":
        if not spec.path or not os.path.isfile(spec.path):
            return False
        palette_tuple = tuple(spec.palette) if spec.palette else None
        raster = load_tiff_from_disk(
            spec.path,
            palette=palette_tuple,
            categorical=spec.categorical,
        )
        if raster is None:
            return False
        add_catalog_raster(m, spec, raster)
        return True

    if spec.source == "gee_image":
        if not GEE_READY or spec.ee_factory is None:
            return False
        cache_key = gee_cache.build_cache_key(GEE_PROJECT, spec.id, spec.vis_params)
        return add_ee_tile_layer(
            m,
            cache_key,
            spec.ee_factory,
            spec.vis_params,
            spec.name,
            opacity=spec.opacity,
            show=spec.show_by_default,
        )

    return False


# ── Sidebar ──────────────────────────────────────────────────────────────────

st.sidebar.image(
    os.path.join(_APP_DIR, "img", "amref_logo.png"),
    use_container_width=True,
)
st.sidebar.markdown(
    '<div style="height:0.5rem;"></div>',
    unsafe_allow_html=True,
)

gee_dot_color = "#10b981" if GEE_READY else "#f59e0b"
gee_dot_label = "GEE connected" if GEE_READY else "GEE offline"
st.sidebar.markdown(
    f'''
    <div class="sidebar-title">Kenya Borehole Explorer</div>
    <div class="gee-pill">
        <span class="gee-dot" style="background:{gee_dot_color};"></span>
        <span>{gee_dot_label}</span>
    </div>
    ''',
    unsafe_allow_html=True,
)

if not GEE_READY:
    if st.sidebar.button("Retry Earth Engine", use_container_width=True):
        try:
            st.cache_resource.clear()
        except Exception:
            pass
        st.rerun()
    if GEE_ERROR:
        with st.sidebar.expander("Connection details"):
            st.write(GEE_ERROR)

# Build map first so layer rendering results can feed sidebar summary.
m = folium.Map(
    location=KENYA_CENTER,
    zoom_start=KENYA_ZOOM,
    tiles=None,
    control_scale=True,
)
folium.TileLayer("CartoDB positron", name="Base map", control=False).add_to(m)
# Centre the default view deterministically on Kenya regardless of the user's
# window aspect ratio. Using a fixed centre + zoom (rather than fit_bounds)
# avoids horizontal drift into Tanzania/Somalia on wide screens.
# Live lat/lon readout as the user moves the mouse (bottom-left of the map).
# Uses Leaflet's built-in MousePosition control - no Streamlit rerun involved,
# so panning/zooming stays buttery smooth.
from folium.plugins import MousePosition  # local import keeps top of file clean

MousePosition(
    position="bottomleft",
    separator=", ",
    prefix="Lat, Lon:",
    num_digits=5,
    lat_formatter="function(num) {return L.Util.formatNum(num, 5);}",
    lng_formatter="function(num) {return L.Util.formatNum(num, 5);}",
).add_to(m)

rendered_ids: set[str] = set()
for spec in CATALOG:
    if _render_catalog_layer(m, spec):
        rendered_ids.add(spec.id)

# Sidebar catalog: one expander per group, counts shown in the label.
DEFAULT_OPEN_GROUPS = {"Evidence", "Geology"}
for group_name, specs in GROUPED_CATALOG.items():
    available_count = sum(
        1
        for spec in specs
        if spec.id in rendered_ids
        or (spec.source != "gee_image" and os.path.isfile(spec.path or ""))
    )
    total = len(specs)
    label = f"{group_name}  ·  {available_count}/{total}"
    with st.sidebar.expander(label, expanded=group_name in DEFAULT_OPEN_GROUPS):
        for spec in specs:
            available = spec.id in rendered_ids
            if spec.source == "gee_image" and not GEE_READY:
                label_class = "layer-name layer-name--disabled"
                suffix = ' <span class="layer-meta">· GEE</span>'
            elif not available:
                label_class = "layer-name layer-name--disabled"
                suffix = ' <span class="layer-meta">· missing</span>'
            else:
                label_class = "layer-name"
                suffix = ""

            tooltip = spec.description.replace('"', "&quot;") if spec.description else ""
            st.markdown(
                f'<div class="layer-row" title="{tooltip}">'
                f'<span class="{label_class}">{spec.name}</span>{suffix}'
                "</div>",
                unsafe_allow_html=True,
            )
            if available:
                legend_html = _render_legend(spec)
                if legend_html:
                    st.markdown(legend_html, unsafe_allow_html=True)

# Upload section (kept as a secondary workflow)
with st.sidebar.expander("Upload layers", expanded=False):
    uploaded_files = st.file_uploader(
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
    st.sidebar.markdown(
        '<div class="section-header">Uploaded layers</div>',
        unsafe_allow_html=True,
    )
    for idx, (name, layer) in enumerate(st.session_state.layers.items()):
        color = get_layer_color(idx)
        dot = f'<span style="color:{color["color"]}; font-size:1.2rem; vertical-align:middle;">●</span>'
        display_name = format_layer_name(name)
        st.sidebar.markdown(
            f'{dot} <span class="layer-name">{display_name}</span>',
            unsafe_allow_html=True,
        )

st.sidebar.markdown(
    '<div style="border-top: 1px solid #475569; margin-top: 2rem; padding-top: 0.5rem;"></div>',
    unsafe_allow_html=True,
)

# ── Yield-class prediction ───────────────────────────────────────────────────

PREDICTION_CLASS_COLORS = {
    "low": "#dc2626",
    "medium": "#f59e0b",
    "high": "#1e40af",
}

PREDICTION_LABEL_DISPLAY = {"low": "Low", "medium": "Medium", "high": "High"}

# 3-class bundle (tertile-balanced low / medium / high).
PREDICTION_MODEL_PATH = os.path.join(_APP_DIR, "models", "yield_tertile.joblib")

model_bundle = load_model(PREDICTION_MODEL_PATH)
model_ok, model_info = model_status(model_bundle)


def _label_display(label: str) -> str:
    return PREDICTION_LABEL_DISPLAY.get(label, label)


def _render_prediction_card(result, bundle: dict | None) -> None:
    """Render a compact low / medium / high result card inside the expander."""
    color = PREDICTION_CLASS_COLORS.get(result.predicted_class, "#0ea5e9")
    probs = result.probabilities
    class_labels = (bundle or {}).get("class_labels") or list(probs.keys())
    bars = "".join(
        f'<div style="display:flex; align-items:center; gap:0.5rem; margin:0.2rem 0;">'
        f'<span style="width:4rem; font-size:0.75rem; color:#cbd5e1;">'
        f'{_label_display(cls)}</span>'
        f'<div style="flex:1; height:6px; background:#1e293b; border-radius:3px; overflow:hidden;">'
        f'<div style="width:{probs.get(cls, 0.0)*100:.0f}%; height:100%; '
        f'background:{PREDICTION_CLASS_COLORS.get(cls, "#0ea5e9")};"></div>'
        f'</div>'
        f'<span style="width:2.5rem; text-align:right; font-size:0.75rem; color:#cbd5e1;">'
        f'{probs.get(cls, 0.0)*100:.0f}%</span>'
        f'</div>'
        for cls in class_labels
    )
    st.markdown(
        f'''
        <div style="margin:0.5rem 0 0.75rem 0; padding:0.75rem 0.9rem;
                    border-radius:6px; background:#0f172a;
                    border:1px solid {color};">
            <div style="display:flex; align-items:center; gap:0.5rem; margin-bottom:0.5rem;">
                <span style="width:0.7rem; height:0.7rem; border-radius:50%; background:{color};"></span>
                <span style="color:#f1f5f9; font-weight:600; font-size:0.95rem;">
                    Predicted yield: {_label_display(result.predicted_class)}
                </span>
            </div>
            {bars}
        </div>
        ''',
        unsafe_allow_html=True,
    )


with st.sidebar.expander("Predict yield class", expanded=model_ok):
    if not model_ok:
        st.info(model_info, icon="ℹ️")
    else:
        if not GEE_READY:
            st.warning(
                "Earth Engine is not connected; live prediction needs GEE to sample features.",
                icon="⚠️",
            )

        st.markdown(
            '<div class="layer-meta">'
            'Read the coordinates off the map (bottom-left readout), type them here '
            'and press <b>Calculate</b>.'
            '</div>',
            unsafe_allow_html=True,
        )

        last_point = st.session_state.get("_last_prediction_key")
        default_lat = last_point[0] if last_point else float(KENYA_CENTER[0])
        default_lon = last_point[1] if last_point else float(KENYA_CENTER[1])

        lat_col, lon_col = st.columns(2)
        lat_input = lat_col.number_input(
            "Latitude",
            min_value=-90.0,
            max_value=90.0,
            value=float(default_lat),
            step=0.0001,
            format="%.5f",
            key="_predict_lat",
        )
        lon_input = lon_col.number_input(
            "Longitude",
            min_value=-180.0,
            max_value=180.0,
            value=float(default_lon),
            step=0.0001,
            format="%.5f",
            key="_predict_lon",
        )

        calc_clicked = st.button(
            "Calculate",
            key="_calc_prediction_btn",
            type="primary",
            use_container_width=True,
            disabled=not GEE_READY,
        )
        if calc_clicked and GEE_READY:
            with st.spinner("Sampling features and predicting yield..."):
                try:
                    result = predict_point(
                        lat=float(lat_input),
                        lon=float(lon_input),
                        data_dir=DATA_DIR,
                        bundle=model_bundle,
                    )
                except Exception as exc:
                    result = None
                    st.error(f"Prediction failed: {exc}")
            if result is not None:
                st.session_state["_last_prediction_key"] = (
                    float(lat_input),
                    float(lon_input),
                )
                st.session_state["_last_prediction_result"] = result

        cached_result = st.session_state.get("_last_prediction_result")
        cached_key = st.session_state.get("_last_prediction_key")
        if cached_result is not None and cached_key is not None:
            lat_res, lon_res = cached_key
            st.markdown(
                f'<div class="layer-meta" style="margin-top:0.4rem;">'
                f'At: <b>{lat_res:.5f}, {lon_res:.5f}</b></div>',
                unsafe_allow_html=True,
            )
            _render_prediction_card(cached_result, model_bundle)


# ── Uploaded overlays + map finalisation ─────────────────────────────────────

for idx, (name, layer) in enumerate(st.session_state.layers.items()):
    add_uploaded_layer_to_map(m, idx, format_layer_name(name), layer)

add_roads_layer(m)

# Marker at the most recent prediction so the user can see which location the
# card in the sidebar refers to. Lives purely on the folium side - no map
# events flow back to Streamlit, so pan/zoom stays rock-solid.
_pred_key = st.session_state.get("_last_prediction_key")
_pred_result = st.session_state.get("_last_prediction_result")
if _pred_key is not None and _pred_result is not None:
    lat_pin, lon_pin = _pred_key
    pred_txt = _label_display(_pred_result.predicted_class)
    top_prob = max(_pred_result.probabilities.values()) * 100
    popup_html = (
        f'<div style="font-size:0.8rem; line-height:1.3;">'
        f'<div style="font-weight:600; color:#111;">Predicted yield: {pred_txt}</div>'
        f'<div style="color:#555; margin-top:0.2rem;">Confidence: {top_prob:.0f}%</div>'
        f'<div style="color:#555; margin-top:0.3rem;">'
        f'{lat_pin:.5f}, {lon_pin:.5f}</div></div>'
    )
    folium.Marker(
        location=[lat_pin, lon_pin],
        tooltip=f"{pred_txt} · {top_prob:.0f}% · {lat_pin:.5f}, {lon_pin:.5f}",
        popup=folium.Popup(popup_html, max_width=260),
        icon=folium.Icon(color="blue", icon="crosshairs", prefix="fa"),
    ).add_to(m)

style_layer_control(m)
folium.LayerControl(collapsed=True, position="topright").add_to(m)

map_key_parts = sorted(rendered_ids) + sorted(st.session_state.layers.keys())
map_key = "kenya_" + "_".join(map_key_parts) if map_key_parts else "kenya_empty"

# ``returned_objects=[]`` disables every map->Streamlit feedback channel. No
# clicks, no zoom events, no center events. That is exactly what we want -
# panning/zooming should never trigger a Python rerun.
st_folium(
    m,
    width="100%",
    height=2000,
    returned_objects=[],
    key=map_key,
)
