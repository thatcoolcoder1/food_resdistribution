import streamlit as st
from datetime import datetime, timedelta
from backend.models import Donation
from backend.services import create_donation, get_all_donations
from config import DEFAULT_CITY_LAT, DEFAULT_CITY_LON

# Display label -> Pydantic-allowed category value
CATEGORY_OPTIONS = {
    "Prepared Meal": "Prepared",
    "Fresh Produce": "Produce",
    "Bakery": "Bakery",
    "Dairy & Packaged": "Dairy",
    "Other": "Other",
}


def render_donor_page():
    st.header("🏪 Donor Portal - Surplus Food Listing")

    col1, col2 = st.columns([1, 1])

    with col1:
        st.subheader("List New Food Item")
        with st.form("donor_form"):
            food_name = st.text_input("Food Item Name", placeholder="e.g. Fresh Baguettes, Salad Boxes")
            category_label = st.selectbox("Food Category", list(CATEGORY_OPTIONS.keys()))
            quantity_kg = st.number_input("Quantity (kg)", min_value=1.0, value=10.0, step=0.5)

            # Keep date and time defaults in sync so the pair is always in the
            # future (now + 6h can roll past midnight while the date stays today)
            default_expiry = datetime.now() + timedelta(hours=6)
            expiry_date = st.date_input("Expiry Date", value=default_expiry.date())
            expiry_time = st.time_input("Expiry Time", value=default_expiry.replace(second=0, microsecond=0).time())

            storage_type = st.selectbox("Storage Condition", ["Room Temp", "Refrigerated", "Frozen"])

            address = st.text_input("Pickup Address", value="Alpha 1, Greater Noida")
            lat = st.number_input("Latitude", value=DEFAULT_CITY_LAT, format="%.4f")
            lon = st.number_input("Longitude", value=DEFAULT_CITY_LON, format="%.4f")

            submitted = st.form_submit_button("Publish Surplus Listing")

            if submitted:
                exp_datetime = datetime.combine(expiry_date, expiry_time)
                try:
                    new_item = Donation(
                        food_name=food_name if food_name else "Surplus Food",
                        food_category=CATEGORY_OPTIONS[category_label],
                        quantity_kg=quantity_kg,
                        expiry_time=exp_datetime,
                        storage_type=storage_type,
                        latitude=lat,
                        longitude=lon,
                        status="AVAILABLE"
                    )
                except Exception as e:
                    st.error(f"Could not publish listing: {e}")
                else:
                    create_donation(new_item)
                    st.success(f"Successfully published listing: '{new_item.food_name}' ({quantity_kg} kg)!")
                    st.rerun()

    with col2:
        st.subheader("Your Active Listings")
        all_items = get_all_donations()
        if not all_items:
            st.info("No active listings yet. Submit a listing using the form on the left.")
        else:
            for item in all_items:
                with st.expander(f"📦 {item['food_name']} ({item['quantity_kg']} kg) - Status: {item['status']}"):
                    st.write(f"**Category:** {item['food_category']}")
                    st.write(f"**Expiry Time:** {item['expiry_time']}")
                    st.write(f"**Storage:** {item['storage_type']}")
                    st.write(f"**Status:** {item['status']}")
