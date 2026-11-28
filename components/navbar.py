import streamlit as st

def render_navbar() -> str:
    st.title("🍲 Food Expiry Redistribution Network")
    st.caption("Connecting Surplus Food Donors with Recipients & Logistics in Real Time")

    selected_role = st.selectbox(
        "Select Portal View:",
        ["Donor", "Recipient Food Bank", "Logistics & Admin"],
        index=0,
        key="nav_role_select"
    )
    return selected_role
