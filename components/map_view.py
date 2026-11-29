import streamlit as st
import folium
from streamlit_folium import st_folium
from config import DEFAULT_CITY_LAT, DEFAULT_CITY_LON


def render_distribution_map(donations, recipients=None, route_plan=None):
    m = folium.Map(location=[DEFAULT_CITY_LAT, DEFAULT_CITY_LON], zoom_start=13)

    for d in donations:
        color = "green" if d["status"] == "AVAILABLE" else "gray"
        folium.Marker(
            [d["latitude"], d["longitude"]],
            popup=f"{d['food_name']} ({d['quantity_kg']}kg)",
            icon=folium.Icon(color=color, icon="info-sign"),
        ).add_to(m)

    # Add recipient markers if provided
    if recipients:
        for r in recipients:
            folium.Marker(
                [r.get("latitude", DEFAULT_CITY_LAT), r.get("longitude", DEFAULT_CITY_LON)],
                popup=f"Recipient: {r.get('name', 'Unknown')}",
                icon=folium.Icon(color="blue", icon="home"),
            ).add_to(m)

    # Draw route stops and polyline if a route plan is provided
    if route_plan and route_plan.get("stops"):
        stop_icons = {
            "Depot": folium.Icon(color="black", icon="home", prefix="fa"),
            "Donor Partner": folium.Icon(color="orange", icon="truck", prefix="fa"),
            "test2": folium.Icon(color="red", icon="info-sign"),
            "test3": folium.Icon(color="red", icon="info-sign"),
        }
        route_coords = []
        for stop in route_plan["stops"]:
            label = stop["label"]
            lat = stop["latitude"]
            lon = stop["longitude"]
            route_coords.append([lat, lon])
            icon = stop_icons.get(label, folium.Icon(color="red", icon="info-sign"))
            folium.Marker(
                [lat, lon],
                popup=f"Route stop: {label}",
                tooltip=label,
                icon=icon,
            ).add_to(m)

        # Draw the route line connecting stops in order
        if len(route_coords) > 1:
            folium.PolyLine(
                route_coords,
                color="blue",
                weight=4,
                opacity=0.8,
                tooltip="Optimized route",
            ).add_to(m)

    st_folium(m, width=1200, height=500)
