import streamlit as st
import folium
from streamlit_folium import st_folium
import rasterio
import numpy as np
from rasterio.plot import reshape_as_image
from folium.raster_layers import ImageOverlay

st.set_page_config(page_title="Kenya Map", layout="wide")
st.title("Kenya")

# --- Sidebar voor lagen ---
st.sidebar.header("Select layers to show")

# Voorbeeld: meerdere TIFF-bestanden (pas namen aan naar jouw bestanden)
tiff_files = {
    "Ground-Water Potential": "data/Ground-Water Potential.tif",

}

# Checkboxen voor lagen
selected_layers = []
for name in tiff_files:
    if st.sidebar.checkbox(name, value=True):
        selected_layers.append(name)

# Checkbox voor markers
show_markers = st.sidebar.checkbox("City markers", value=True)

# --- Basiskaart ---
m = folium.Map(
    location=[0.0236, 37.9062],  # Midden van Kenya
    zoom_start=6,
    tiles='OpenStreetMap'
)

# --- Voeg TIFF-lagen toe ---
for layer_name in selected_layers:
    tiff_path = tiff_files[layer_name]
    with rasterio.open(tiff_path) as src:
        array = src.read()
        bounds = src.bounds

    # Omvormen naar RGB
    if array.shape[0] == 3:
        array = reshape_as_image(array)
    elif array.shape[0] == 1:
        array = array[0]
        array = np.stack([array]*3, axis=2)

    # Normaliseer naar 0-255
    array_min, array_max = array.min(), array.max()
    array = ((array - array_min) / (array_max - array_min) * 255).astype(np.uint8)

    # Voeg overlay toe
    img_overlay = ImageOverlay(
        image=array,
        bounds=[[bounds.bottom, bounds.left], [bounds.top, bounds.right]],
        opacity=0.6,
        interactive=True,
        cross_origin=False,
        name=layer_name,
        zindex=1
    )
    img_overlay.add_to(m)

# --- Voeg stedenmarkers toe ---
if show_markers:
    kenya_cities = {
        'Nairobi': [-1.286389, 36.817223],
        'Mombasa': [-4.043477, 39.668206],
        'Kisumu': [-0.101955, 34.761887],
        'Nakuru': [-0.303099, 36.080154],
        'Eldoret': [0.514277, 35.269314]
    }

    for city_name, [lat, lon] in kenya_cities.items():
        folium.Marker(
            location=[lat, lon],
            popup=city_name,
            tooltip=city_name,
            icon=folium.Icon(color='red', icon='info-sign')
        ).add_to(m)

# --- Folium LayerControl (voor interactief aan/uitzetten van lagen) ---
folium.LayerControl().add_to(m)

# --- Toon de kaart ---
st_folium(m, width=800, height=600)