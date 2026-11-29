import streamlit as st
import pandas as pd
from backend.services import (
    get_analytics_summary,
    get_all_donations,
    get_donation,
    get_all_claims,
    get_all_users,
    get_users_by_role,
    get_user,
    update_claim_status,
    delete_donation,
    approve_claim,
    reject_claim,
)
from components.map_view import render_distribution_map
from engine.routing import solve_vehicle_routing
from engine.matching import get_logistics_matching_report


def render_admin_page():
    st.header("📊 Admin & Logistics Operations Dashboard")

    summary = get_analytics_summary()

    # Metric Row (FS-2.14: total food donated vs redistributed)
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Food Donated", f"{summary['total_donated_kg']} kg")
    m2.metric("Total Food Redistributed", f"{summary['total_rescued_kg']} kg")
    m3.metric("Meals Provided", f"{summary['meals_provided']}")
    m4.metric("Active Listings", f"{summary['active_listings']}")

    st.divider()

    # ── Claim Management (FS-2.13: Delivery tracking) ─────────────────
    st.subheader("📋 Claim Management — Delivery Tracking")

    # Delivery stage order (pickup → transit → delivery)
    stage_order = ["PENDING", "APPROVED", "IN_TRANSIT", "COMPLETED"]
    stage_labels = {
        "PENDING": "Requested",
        "APPROVED": "Approved / Pickup",
        "IN_TRANSIT": "In Transit",
        "COMPLETED": "Delivered",
    }
    stage_colors = {
        "PENDING": "🔵",
        "APPROVED": "🟡",
        "IN_TRANSIT": "🟠",
        "COMPLETED": "🟢",
    }
    REJECTED_COLOR = "🔴"

    claims = get_all_claims()

    if claims:
        # Summary chips of claims by stage
        stage_counts = {s: 0 for s in stage_order}
        for claim in claims:
            s = claim.get("status", "PENDING")
            if s in stage_counts:
                stage_counts[s] += 1

        chip_cols = st.columns(len(stage_order) + 1)
        for i, s in enumerate(stage_order):
            chip_cols[i].metric(
                f"{stage_colors[s]} {stage_labels[s]}",
                stage_counts[s],
            )
        chip_cols[-1].metric(f"{REJECTED_COLOR} Rejected",
                             sum(1 for c in claims if c.get("status") == "REJECTED"))

    st.divider()

    if claims:
        for claim in claims:
            status = str(claim.get("status", "PENDING")).upper()
            stage_idx = stage_order.index(status) if status in stage_order else 0
            stage_progress = stage_idx / (len(stage_order) - 1)

            with st.expander(
                f"{stage_colors.get(status, '⚪')} Claim #{claim.get('id', 'N/A')} — "
                f"{stage_labels.get(status, status)}"
            ):
                # Look up recipient name for display
                recipient = get_user(claim.get('recipient_id'))
                recipient_name = recipient.get('name', 'Unknown Recipient') if recipient else 'Unknown Recipient'
                donor = get_donation(claim.get('donation_id'))
                donor_name = donor.get('donor_name', 'Unknown Donor') if donor else 'Unknown Donor'
                food_name = donor.get('food_name', 'Unknown') if donor else 'Unknown'

                col1, col2, col3 = st.columns(3)
                col1.write(f"**Donation:** {food_name}")
                col2.write(f"**Recipient:** {recipient_name}")
                col3.write(f"**Quantity:** {claim.get('allocated_quantity_kg', 'N/A')} kg")

                # Delivery progress bar
                st.progress(stage_progress, text=f"Delivery stage: {stage_labels.get(status, status)}")

                # Status transition
                status_options = stage_order + ["REJECTED"]
                current_status = status
                new_status = st.selectbox(
                    "Update status",
                    status_options,
                    index=status_options.index(current_status) if current_status in status_options else 0,
                    key=f"claim_status_{claim.get('id')}",
                )
                if st.button("Save status", key=f"save_claim_{claim.get('id')}"):
                    updated = update_claim_status(str(claim.get("id")), new_status)
                    if updated:
                        # When delivered, mark the donation as DELIVERED
                        if new_status == "COMPLETED":
                            donation = get_donation(str(claim.get("donation_id")))
                            if donation:
                                donation_id = str(donation.get("id"))
                                for d in get_all_donations():
                                    if str(d.get("id")) == donation_id:
                                        d["status"] = "DELIVERED"
                                        break
                        st.success(f"Claim status updated to {new_status}")
                        st.rerun()
                    else:
                        st.error("Failed to update claim status")

                # Admin quick actions
                if status == "PENDING":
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
                elif status == "APPROVED":
                    if st.button("🚚 Mark In Transit", key=f"transit_{claim.get('id')}"):
                        updated = update_claim_status(str(claim.get("id")), "IN_TRANSIT")
                        if updated:
                            st.success("Claim marked as In Transit")
                            st.rerun()
                        else:
                            st.error("Failed to update claim")
                elif status == "IN_TRANSIT":
                    if st.button("📦 Mark Delivered", key=f"deliver_{claim.get('id')}"):
                        updated = update_claim_status(str(claim.get("id")), "COMPLETED")
                        if updated:
                            st.success("Claim marked as Delivered")
                            st.rerun()
                        else:
                            st.error("Failed to update claim")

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
        st.dataframe(recipient_df, width='stretch')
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
            st.dataframe(category_df, width='stretch')
    else:
        st.info("No donation listings available to visualize.")

    # ── Analytics (FS-2.14) ─────────────────────────────────────────────
    st.subheader("📈 Analytics")
    summary = get_analytics_summary()
    a1, a2, a3, a4, a5 = st.columns(5)
    a1.metric("Total Food Donated", f"{summary['total_donated_kg']} kg")
    a2.metric("Total Food Rescued", f"{summary['total_rescued_kg']} kg")
    a3.metric("Meals Provided", f"{summary['meals_provided']}")
    a4.metric("CO₂ Saved", f"{summary['co2_saved_kg']} kg")
    a5.metric("Active Listings", f"{summary['active_listings']}")

    st.divider()

    # ── Logistics Matching Report (AI-2.6) ────────────────────────────
    st.subheader("📦 Logistics Matching Report (AI-2.6)")

    recipients = get_users_by_role("RECIPIENT")
    if recipients:
        recipient_options = {r["name"]: r["id"] for r in recipients}
        selected_recipient = st.selectbox(
            "Generate logistics report for:",
            list(recipient_options.keys()),
            key="logistics_recipient_select"
        )

        if st.button("🚚 Generate Dispatch Report", key="gen_logistics_report"):
            report = get_logistics_matching_report(recipient_options[selected_recipient], top_n=10)

            if report:
                st.success(f"Generated {len(report)} dispatch-ready matches")
                for item in report:
                    with st.expander(
                        f"{item.food_name} ({item.quantity_kg}kg) | Donor: {item.donor_name} → Recipient: {item.recipient_name} | {item.urgency_level} - {item.recommended_action}"
                    ):
                        st.write(f"**Hours left:** {item.hours_remaining:.1f}h")
                        st.write(f"**Distance:** {item.distance_km:.1f} km")
                        st.write(
                            f"**Pickup:** ({item.pickup_lat:.4f}, {item.pickup_lon:.4f})"
                        )
                        st.write(
                            f"**Delivery:** ({item.delivery_lat:.4f}, {item.delivery_lon:.4f})"
                        )
                        st.write(
                            f"**Storage compatible:** {'✅' if item.storage_compatible else '❌'}"
                        )
                        st.write(f"**Category match:** {item.category_match_score:.0%}")
                        for note in item.notes:
                            st.caption(note)
            else:
                st.info("No matches found for this recipient")
    else:
        st.error("No recipients in database")