import streamlit as st


def initialize_layer_state() -> None:
    if "layers" not in st.session_state:
        st.session_state.layers = {}
        return

    stale = [
        key
        for key, value in st.session_state.layers.items()
        if value.get("type") == "raster" and "rgba" not in value.get("raster", {})
    ]
    for key in stale:
        del st.session_state.layers[key]