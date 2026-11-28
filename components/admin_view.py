import streamlit as st
import pandas as pd
from backend.services import (
    get_analytics_summary,
    get_all_donations,
    get_all_claims,
    get_all_users,
    update_claim_status,
    delete_donation,
    approve_claim,
    reject_claim,
)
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

    # ── Claim Management ──────────────────────────────────────────
    st.subheader("📋 Claim Management")
    claims = get_all_claims()

    if claims:
        for claim in claims:
            with st.expander(f"Claim #{claim.get('id', 'N/A')} — {claim.get('status', 'PENDING')}"):
                col1, col2, col3 = st.columns(3)
                col1.write(f"**Donation ID:** {claim.get('donation_id', 'N/A')}")
                col2.write(f"**Recipient ID:** {claim.get('recipient_id', 'N/A')}")
                col3.write(f"**Quantity:** {claim.get('allocated_quantity_kg', 'N/A')} kg")

                status_options = ["PENDING", "APPROVED", "REJECTED", "IN_TRANSIT", "COMPLETED"]
                current_status = claim.get("status", "PENDING")
                new_status = st.selectbox(
                    "Update status",
                    status_options,
                    index=status_options.index(current_status) if current_status in status_options else 0,
                    key=f"claim_status_{claim.get('id')}",
                )
                if st.button("Save status", key=f"save_claim_{claim.get('id')}"):
                    updated = update_claim_status(str(claim.get("id")), new_status)
                    if updated:
                        st.success(f"Claim status updated to {new_status}")
                        st.rerun()
                    else:
                        st.error("Failed to update claim status")

                # Admin approve/reject actions
                if claim.get("status") == "PENDING":
                    col_a, col_b = st.columns(2)
                    with col_a:
                        if st.button("✅ Approve", key=f"approve_{claim.get('id')}"):
                            updated = approve_claim(str(claim.get("id")))
                            if updated:
                                st.success("Claim approved!")
                                st.rerun()
                            else:
                                st.error("Failed to approve claim")
                    with col_b:
                        if st.button("❌ Reject", key=f"reject_{claim.get('id')}"):
                            updated = reject_claim(str(claim.get("id")))
                            if updated:
                                st.success("Claim rejected!")
                                st.rerun()
                            else:
                                st.error("Failed to reject claim")

    st.divider()

    # ── User Management ───────────────────────────────────────────
    st.subheader("👥 User Management")
    users = get_all_users()

    if users:
        for user in users:
            with st.expander(f"{user.get('name', 'Unknown')} — {user.get('role', 'N/A')}"):
                col1, col2 = st.columns(2)
                col1.write(f"**ID:** {user.get('id', 'N/A')}")
                col1.write(f"**Role:** {user.get('role', 'N/A')}")
                col2.write(f"**Address:** {user.get('address', 'N/A')}")
                col2.write(f"**Contact:** {user.get('contact_email', 'N/A')}")
    else:
        st.info("No users found.")

    st.divider()

    # ── Listing Management (Donations) ────────────────────────────
    st.subheader("🍽️ Donation Listing Management")
    donations = get_all_donations()

    if donations:
        for donation in donations:
            with st.expander(f"{donation.get('food_name', 'Unknown')} — {donation.get('status', 'AVAILABLE')}"):
                col1, col2, col3 = st.columns(3)
                col1.write(f"**Donor:** {donation.get('donor_name', 'N/A')}")
                col2.write(f"**Quantity:** {donation.get('quantity_kg', 'N/A')} kg")
                col3.write(f"**Status:** {donation.get('status', 'N/A')}")
                col1.write(f"**Category:** {donation.get('food_category', 'N/A')}")
                col2.write(f"**Storage:** {donation.get('storage_type', 'N/A')}")
                col3.write(f"**Expiry:** {donation.get('expiry_time', 'N/A')}")

                if st.button("🗑️ Remove Listing", key=f"delete_donation_{donation.get('id')}", type="secondary"):
                    with st.spinner("Removing listing..."):
                        success = delete_donation(str(donation.get("id")))
                        if success:
                            st.success(f"Listing '{donation.get('food_name')}' removed.")
                            st.rerun()
                        else:
                            st.error("Failed to remove listing.")
    else:
        st.info("No donation listings found.")

    st.divider()

    # ── Map & Routing (FS-2.12) ───────────────────────────────────
    st.subheader("🗺️ Live Geographic Distribution & Route Optimization")

    donations = get_all_donations()
    recipients = [u for u in get_all_users() if u.get("role") == "RECIPIENT"]

    # Keep the last generated plan so the map keeps showing the route across reruns
    route_plan = st.session_state.get("admin_route_plan")

    col_run, col_clear = st.columns([1, 1])
    with col_run:
        if st.button("🚀 Run Vehicle Route Optimization (OR-Tools)"):
            route_plan = solve_vehicle_routing(donations)
            st.session_state["admin_route_plan"] = route_plan
            st.success(f"Route Plan Generated! Total distance: {route_plan['total_distance_km']} km")
    with col_clear:
        if route_plan and st.button("🧹 Clear Route"):
            st.session_state.pop("admin_route_plan", None)
            st.rerun()

    if route_plan:
        with st.expander("Route plan details"):
            st.json(route_plan)

    render_distribution_map(donations, recipients=recipients, route_plan=route_plan)

    # ── Allocation Visualization (FS-2.11) ────────────────────────────
    st.subheader("📊 Food Allocation Visualization")

    donations = get_all_donations()
    claims = get_all_claims()

    # Map donation_id -> donation for lookup
    donation_map = {str(d.get("id")): d for d in donations}

    # Aggregate allocated quantity per recipient (claims carry recipient_id)
    recipient_totals = {}
    for claim in claims:
        recipient = claim.get("recipient_id", "Unknown")
        qty = claim.get("allocated_quantity_kg", 0.0) or 0.0
        recipient_totals[recipient] = recipient_totals.get(recipient, 0.0) + qty

    if recipient_totals:
        st.markdown("**Allocated Food by Recipient**")
        recipient_df = pd.DataFrame(
            {"Recipient": list(recipient_totals.keys()),
             "Allocated (kg)": list(recipient_totals.values())}
        ).set_index("Recipient")
        st.bar_chart(recipient_df)
        st.dataframe(recipient_df, use_container_width=True)
    else:
        st.info("No claims yet - nothing has been allocated to recipients.")

    # Distribution of donated food by category (uses donations)
    category_totals = {}
    for donation in donations:
        category = donation.get("food_category", "Other")
        qty = donation.get("quantity_kg", 0.0) or 0.0
        category_totals[category] = category_totals.get(category, 0.0) + qty

    if category_totals:
        col_bar, col_tbl = st.columns([3, 2])
        with col_bar:
            st.markdown("**Donated Food by Category**")
            category_df = pd.DataFrame(
                {"Category": list(category_totals.keys()),
                 "Total (kg)": list(category_totals.values())}
            ).set_index("Category")
            st.bar_chart(category_df)
        with col_tbl:
            st.markdown("**Category Breakdown**")
            st.dataframe(category_df, use_container_width=True)
    else:
        st.info("No donation listings available to visualize.")
