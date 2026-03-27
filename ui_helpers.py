import streamlit as st

from constants import APP_CSS, PAGE_CONFIG


def configure_page() -> None:
    st.set_page_config(**PAGE_CONFIG)


def apply_global_styles() -> None:
    st.markdown(APP_CSS, unsafe_allow_html=True)