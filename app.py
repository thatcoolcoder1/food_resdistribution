import streamlit as st
from components.navbar import render_navbar
from components.donor_view import render_donor_page
from components.recipient_view import render_recipient_page
from components.admin_view import render_admin_page

st.set_page_config(
    page_title="Food Expiry Redistribution Network",
    page_icon="🍲",
    layout="wide",
    initial_sidebar_state="expanded",
)

def main():
    if "user_role" not in st.session_state:
        st.session_state["user_role"] = "Donor"

    selected_role = render_navbar()
    st.session_state["user_role"] = selected_role

    st.divider()

    if selected_role == "Donor":
        render_donor_page()
    elif selected_role == "Recipient Food Bank":
        render_recipient_page()
    elif selected_role == "Logistics & Admin":
        render_admin_page()

if __name__ == "__main__":
    main()
