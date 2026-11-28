import streamlit as st
import folium
from streamlit_folium import st_folium
from config import DEFAULT_CITY_LAT, DEFAULT_CITY_LON

def render_distribution_map(donations):
    m = folium.Map(location=[DEFAULT_CITY_LAT, DEFAULT_CITY_LON], zoom_start=13)

    for d in donations:
        color = "green" if d["status"] == "AVAILABLE" else "gray"
        folium.Marker(
            [d["latitude"], d["longitude"]],
            popup=f"{d['food_name']} ({d['quantity_kg']}kg)",
            icon=folium.Icon(color=color, icon="info-sign"),
        ).add_to(m)

    st_folium(m, width=1200, height=500)
