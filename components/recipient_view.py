import streamlit as st
from backend.services import (
    get_all_donations,
    claim_donation,
    get_users_by_role,
    check_subscription_active,
    subscribe_user,
    get_user,
)
from engine.matching import get_ranked_matches_for_recipient, get_category_based_recommendations

def render_recipient_page():
    st.header("🤝 Recipient Portal - Food Bank & NGO Matching")

    # Fetch actual recipient users from database
    recipients = get_users_by_role("RECIPIENT")
    if not recipients:
        st.error("No recipient organizations found. Please seed the database first.")
        return

    recipient_options = {r["name"]: r["id"] for r in recipients}
    recipient_name = st.selectbox(
        "Select Your Organization:",
        list(recipient_options.keys())
    )
    recipient_id = recipient_options[recipient_name]
    st.write(f"DEBUG: recipient_id = {recipient_id}")

    # Subscription status check
    sub_active, sub_message = check_subscription_active(recipient_id)
    sub_user = get_user(recipient_id) or {}
    sub_status = sub_user.get("subscription_status", "unsubscribed")
    sub_plan = sub_user.get("subscription_plan", "basic")
    sub_expiry = sub_user.get("subscription_expiry")

    if not sub_active:
        st.warning(f"⚠️ {sub_message}")
    else:
        expiry_txt = ""
        if sub_expiry:
            expiry_txt = f" — expires {str(sub_expiry)[:10]}"
        st.success(f"✅ Subscription active ({sub_plan} plan){expiry_txt}")

    with st.expander("💳 Subscription plan", expanded=not sub_active):
        st.write(
            "**Basic Plan — ₹999 / 30 days**  \n"
            "Claim unlimited food donations and receive priority matching."
        )
        btn_label = "Renew for ₹999" if sub_status == "paid" else "Subscribe for ₹999"
        if st.button(btn_label, key=f"subscribe_{recipient_id}", type="primary"):
            try:
                updated = subscribe_user(recipient_id, plan="basic", months=1)
                expiry_new = str(updated.get("subscription_expiry", ""))[:10]
                st.success(f"Payment successful! Subscription active until {expiry_new}.")
                st.rerun()
            except Exception as e:
                st.error(f"Subscription failed: {e}")

    # Category preference selector
    st.subheader("🎯 Your Category Preferences")
    col_pref1, col_pref2, col_pref3, col_pref4, col_pref5 = st.columns(5)
    with col_pref1:
        pref_prepared = st.checkbox("Prepared Meals", value=True)
    with col_pref2:
        pref_produce = st.checkbox("Fresh Produce", value=True)
    with col_pref3:
        pref_bakery = st.checkbox("Bakery", value=True)
    with col_pref4:
        pref_dairy = st.checkbox("Dairy", value=True)
    with col_pref5:
        pref_other = st.checkbox("Other", value=True)

    # Storage capability
    storage_cap = st.selectbox("Your Storage Capability:", ["Room Temp", "Refrigerated", "Frozen"])

    st.divider()

    st.subheader("Intelligent Food Match Recommendations")

    matches = get_ranked_matches_for_recipient(recipient_id=recipient_id)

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
            # Show urgency breakdown
            with st.expander("📊 Urgency Details"):
                factors = match.get("urgency_factors", {})
                st.write(f"**Base Urgency:** {factors.get('base_urgency', 'N/A')}")
                st.write(f"**Storage Multiplier:** {factors.get('storage_multiplier', 'N/A')}x ({factors.get('storage_type', 'N/A')})")
                st.write(f"**Category Multiplier:** {factors.get('category_multiplier', 'N/A')}x ({factors.get('food_category', 'N/A')})")

            # Show category match details
            with st.expander("🎯 Category Match Details"):
                cat_score_pct = int(match.get("category_match_score", 0) * 100)
                st.write(f"**Score:** {cat_score_pct}%")
                if match.get("nutritional_balance"):
                    nb = match["nutritional_balance"]
                    if "balance_score" in nb:
                        st.write(f"**Nutritional Balance:** {nb['balance_score']*100:.0f}%")
                    if "current" in nb:
                        st.write("**Current Nutrition:**")
                        for k, v in nb["current"].items():
                            st.write(f"  - {k}: {v:.2f}")

            # Claim button disabled if storage incompatible OR subscription inactive
            claim_disabled = (not match.get("storage_compatible", True)) or (not sub_active)
            button_help = "Subscription required to claim food" if not sub_active else None
            claimed = st.button(
                "Claim Food",
                key=f"claim_{don['id']}",
                disabled=claim_disabled,
                help=button_help,
            )
            if claimed:
                try:
                    claim_donation(don["id"], recipient_id=recipient_id, quantity_kg=don["quantity_kg"])
                    st.success(f"Claimed {don['food_name']}!")
                    st.rerun()
                except PermissionError as e:
                    st.error(str(e))

        st.divider()

    # Category-based diversity recommendations
    st.subheader("🌈 Diverse Category Recommendations")
    st.caption("Items that add nutritional variety to your inventory")

    diverse_matches = get_category_based_recommendations(recipient_id=recipient_id, top_n=3)

    if diverse_matches:
        for dm in diverse_matches:
            with st.expander(f"{dm['food_name']} ({dm['food_category']}, {dm['quantity_kg']}kg) - Match: {int(dm['category_match_score']*100)}%"):
                st.write(f"**Storage:** {dm['storage_type']} {'✅' if dm['storage_compatible'] else '❌'}")
                for note in dm.get("match_notes", []):
                    st.caption(note)
                if dm.get("nutritional_balance") and "balance_score" in dm["nutritional_balance"]:
                    st.write(f"**Nutritional Balance Contribution:** {dm['nutritional_balance']['balance_score']*100:.0f}%")
    else:
        st.info("No diverse category recommendations available.")