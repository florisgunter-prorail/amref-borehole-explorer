import streamlit as st
import folium
from streamlit_folium import st_folium
import pandas as pd

st.set_page_config(page_title="Kenya Map", layout="wide")
st.title("Map of Kenya with different layers")

# Create a map centered on Kenya using OpenStreetMap
m = folium.Map(
    location=[0.0236, 37.9062],  # Center of Kenya
    zoom_start=6,
    tiles='OpenStreetMap'
)

# Example data for markers
kenya_cities = {
    'Nairobi': [-1.286389, 36.817223],
    'Mombasa': [-4.043477, 39.668206],
    'Kisumu': [-0.101955, 34.761887],
    'Nakuru': [-0.303099, 36.080154],
    'Eldoret': [0.514277, 35.269314]
}

# Add markers for each city
for city_name, [lat, lon] in kenya_cities.items():
    folium.Marker(
        location=[lat, lon],
        popup=city_name,
        tooltip=city_name,
        icon=folium.Icon(color='red', icon='info-sign')
    ).add_to(m)

# Display the map
st_folium(m, width=700, height=500)