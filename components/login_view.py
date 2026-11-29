import streamlit as st
from backend.services import login_user, get_users_by_role


def render_login_page() -> bool:
    """Render login page. Returns True if logged in, False otherwise."""

    # If already logged in, show user info and logout button
    if st.session_state.get("logged_in") and st.session_state.get("user"):
        user = st.session_state["user"]
        with st.sidebar:
            st.success(f"Logged in as: **{user['name']}** ({user['role']})")
            if st.button("🚪 Logout", key="logout_btn", use_container_width=True):
                for key in ["logged_in", "user", "user_role"]:
                    if key in st.session_state:
                        del st.session_state[key]
                st.rerun()
        return True

    st.title("🍲 Food Expiry Redistribution Network")
    st.caption("Connecting Surplus Food Donors with Recipients & Logistics in Real Time")
    st.divider()

    # Role selection
    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("🏢 Donor Portal", use_container_width=True, key="role_donor"):
            st.session_state["selected_role"] = "DONOR"
            st.rerun()
    with col2:
        if st.button("🏪 Recipient Portal", use_container_width=True, key="role_recipient"):
            st.session_state["selected_role"] = "RECIPIENT"
            st.rerun()
    with col3:
        if st.button("🚚 Logistics & Admin", use_container_width=True, key="role_admin"):
            st.session_state["selected_role"] = "LOGISTICS"
            st.rerun()

    st.divider()

    # Default to Donor if not selected
    selected_role = st.session_state.get("selected_role", "DONOR")

    # Check if there are any users for this role
    users = get_users_by_role(selected_role)
    if not users:
        st.warning(f"No {selected_role} accounts found. Please contact administrator to create an account.")
        st.info("Use the test credentials below for demo:")
        if selected_role == "DONOR":
            st.code("Email: donor@test.com\nPassword: donor123")
        elif selected_role == "RECIPIENT":
            st.code("Email: recipient@test.com\nPassword: recipient123")
        else:
            st.code("Email: admin@test.com\nPassword: admin123")
        return False

    st.subheader(f"🔐 {selected_role} Login")

    with st.form(f"login_form_{selected_role}"):
        email = st.text_input("Email", placeholder="Enter your email")
        password = st.text_input("Password", type="password", placeholder="Enter your password")
        submit = st.form_submit_button("Login", use_container_width=True)

        if submit:
            if not email or not password:
                st.error("Please enter both email and password")
            else:
                user = login_user(email, password, selected_role)
                if user:
                    st.session_state["logged_in"] = True
                    st.session_state["user"] = user
                    st.session_state["user_role"] = selected_role
                    st.success(f"Welcome, {user['name']}!")
                    st.rerun()
                else:
                    st.error("Invalid email, password, or role")

    # Demo credentials hint
    with st.expander("🔑 Demo Credentials"):
        st.markdown("""
        **Donor:** donor@test.com / donor123
        **Recipient:** recipient@test.com / recipient123
        **Logistics/Admin:** admin@test.com / admin123
        """)

    return False


def require_login(allowed_roles: list = None) -> bool:
    """
    Decorator-like function to protect pages.
    Returns True if user is logged in and has required role.
    """
    if not st.session_state.get("logged_in") or not st.session_state.get("user"):
        st.warning("Please log in to access this page")
        return False

    user_role = st.session_state.get("user", {}).get("role")
    if allowed_roles and user_role not in allowed_roles:
        st.error(f"Access denied. Required role: {', '.join(allowed_roles)}")
        return False

    return True