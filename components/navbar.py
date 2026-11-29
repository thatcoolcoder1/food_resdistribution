import streamlit as st

def render_navbar() -> str:
    """Render navbar with user info and portal navigation."""
    user = st.session_state.get("user")
    user_role = st.session_state.get("user_role")

    if user:
        st.title("🍲 Food Expiry Redistribution Network")
        st.caption(f"Logged in as: **{user['name']}** ({user_role})")
    else:
        st.title("🍲 Food Expiry Redistribution Network")
        st.caption("Connecting Surplus Food Donors with Recipients & Logistics in Real Time")

    # Show portal based on role - no dropdown since role is fixed after login
    return user_role
