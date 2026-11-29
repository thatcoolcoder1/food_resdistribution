import streamlit as st
from components.navbar import render_navbar
from components.donor_view import render_donor_page
from components.recipient_view import render_recipient_page
from components.admin_view import render_admin_page
from components.login_view import render_login_page, require_login

st.set_page_config(
    page_title="Food Expiry Redistribution Network",
    page_icon="🍲",
    layout="wide",
    initial_sidebar_state="expanded",
)


def ensure_demo_users():
    """Create demo users if they don't exist."""
    import backend.services as services
    import hashlib
    import secrets
    from backend.models import User

    def hash_password(password: str) -> str:
        salt = secrets.token_hex(16)
        return hashlib.sha256((password + salt).encode()).hexdigest() + ":" + salt

    demo_users = [
        User(
            name="Test Donor Inc.",
            role="DONOR",
            address="Alpha 1, Greater Noida, Uttar Pradesh",
            latitude=28.4764,
            longitude=77.5140,
            contact_email="donor@test.com",
            password_hash=hash_password("donor123")
        ),
        User(
            name="Hope Food Bank",
            role="RECIPIENT",
            address="Knowledge Park III, Greater Noida, Uttar Pradesh",
            latitude=28.449951728008557,
            longitude=77.5249831781375,
            contact_email="recipient@test.com",
            password_hash=hash_password("recipient123"),
            subscription_status="paid"  # Pre-subscribed for testing paywall
        ),
        User(
            name="Food Rescue Malaysia Updated",
            role="RECIPIENT",
            address="789 Charity Road, Petaling Jaya",
            latitude=3.10,
            longitude=101.64,
            contact_email="foodrescue@test.com",
            password_hash=hash_password("recipient123"),
            subscription_status="paid"  # Pre-subscribed for testing paywall
        ),
        User(
            name="Logistics Team Alpha",
            role="LOGISTICS",
            address="321 Logistics Hub, Shah Alam",
            latitude=3.07,
            longitude=101.54,
            contact_email="logistics@test.com",
            password_hash=hash_password("admin123")
        ),
        User(
            name="System Administrator",
            role="ADMIN",
            address="Admin Office, Putrajaya",
            latitude=2.92,
            longitude=101.69,
            contact_email="admin@test.com",
            password_hash=hash_password("admin123")
        ),
    ]

    # Check existing users
    existing_emails = set()
    if services._is_db_configured():
        try:
            users = services.get_all_users()
            for u in users:
                existing_emails.add(u.get("contact_email", "").lower())
        except Exception:
            pass
    else:
        for u in services._in_memory_users:
            existing_emails.add(u.get("contact_email", "").lower())

    # Create missing demo users
    for user in demo_users:
        if user.contact_email.lower() not in existing_emails:
            services.create_user(user)


def main():
    # Ensure demo users exist (for in-memory mode)
    ensure_demo_users()

    # Initialize session state
    if "logged_in" not in st.session_state:
        st.session_state["logged_in"] = False
    if "user" not in st.session_state:
        st.session_state["user"] = None
    if "user_role" not in st.session_state:
        st.session_state["user_role"] = None

    # Render login page
    if not render_login_page():
        return  # Not logged in, stop here

    # User is logged in, show the appropriate page
    user_role = st.session_state.get("user_role")
    user = st.session_state.get("user")

    st.divider()

    if user_role == "DONOR":
        render_donor_page()
    elif user_role == "RECIPIENT":
        render_recipient_page()
    elif user_role in ["LOGISTICS", "ADMIN"]:
        render_admin_page()

if __name__ == "__main__":
    main()
