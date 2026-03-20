import streamlit as st

from constants import APP_CSS, PAGE_CONFIG, RASTER_GRADIENT


def configure_page() -> None:
    st.set_page_config(**PAGE_CONFIG)


def apply_global_styles() -> None:
    st.markdown(APP_CSS, unsafe_allow_html=True)


def raster_legend_html(vmin: float, vmax: float) -> str:
    return (
        f'<div style="margin: 2px 0 8px 1.75rem;">'
        f'<div class="legend-bar" style="background: {RASTER_GRADIENT};"></div>'
        f'<div class="legend-labels"><span>{vmin:.1f}</span><span>{vmax:.1f}</span></div>'
        f"</div>"
    )


def heatmap_legend_html() -> str:
    gradient = "linear-gradient(to right, rgba(0,0,255,0), #0000ff, #00ff00, #ffff00, #ff0000)"
    return (
        '<div style="margin: 2px 0 8px 1.75rem;">'
        f'<div class="legend-bar" style="background: {gradient};"></div>'
        '<div class="legend-labels"><span>Low</span><span>High</span></div>'
        "</div>"
    )