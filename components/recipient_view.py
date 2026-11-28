import streamlit as st
from backend.services import get_all_donations, claim_donation
from engine.matching import get_ranked_matches_for_recipient

def render_recipient_page():
    st.header("🤝 Recipient Portal - Food Bank & NGO Matching")

    recipient_name = st.selectbox(
        "Select Your Organization:",
        ["Hope Community Food Bank", "City Shelter NGO", "Care Center"]
    )

    st.subheader("Intelligent Food Match Recommendations")

    matches = get_ranked_matches_for_recipient(recipient_id=recipient_name)

    if not matches:
        st.info("No matching food listings currently available.")
        return

    for match in matches:
        don = match["donation"]
        score_pct = int(match["match_score"] * 100)
        urgency = match["urgency_level"]
        dist = match["distance_km"]

        col1, col2, col3 = st.columns([3, 1, 1])

        with col1:
            st.markdown(f"### {don['food_name']} ({don['quantity_kg']} kg)")
            st.write(f"**Category:** {don['food_category']} | **Storage:** {don['storage_type']}")
            st.write(f"**Location:** ({don['latitude']}, {don['longitude']}) - **{dist} km** away")

        with col2:
            st.metric("Match Score", f"{score_pct}%")
            if urgency == "CRITICAL":
                st.error("🚨 CRITICAL EXPIRY")
            elif urgency == "HIGH":
                st.warning("⚠️ HIGH URGENCY")
            else:
                st.info(f"Priority: {urgency}")

        with col3:
            if st.button("Claim Food", key=f"claim_{don['id']}"):
                claim_donation(don["id"], recipient_id=recipient_name, quantity_kg=don["quantity_kg"])
                st.success(f"Claimed {don['food_name']}!")
                st.rerun()

        st.divider()
