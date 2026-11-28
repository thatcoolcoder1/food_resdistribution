import streamlit as st
from backend.services import get_analytics_summary, get_all_donations
from components.map_view import render_distribution_map
from engine.routing import solve_vehicle_routing

def render_admin_page():
    st.header("📊 Admin & Logistics Operations Dashboard")

    summary = get_analytics_summary()

    # Metric Row
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Food Rescued", f"{summary['total_rescued_kg']} kg")
    m2.metric("Meals Provided", f"{summary['meals_provided']}")
    m3.metric("CO₂ Saved", f"{summary['co2_saved_kg']} kg")
    m4.metric("Active Listings", f"{summary['active_listings']}")

    st.divider()

    st.subheader("🗺️ Live Geographic Distribution & Route Optimization")

    donations = get_all_donations()

    if st.button("🚀 Run Vehicle Route Optimization (OR-Tools)"):
        route_plan = solve_vehicle_routing(donations)
        st.success(f"Route Plan Generated! Total distance: {route_plan['total_distance_km']} km")
        st.json(route_plan)

    render_distribution_map(donations)
