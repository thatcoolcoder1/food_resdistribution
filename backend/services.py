
from typing import List, Optional
from datetime import datetime
import logging

import streamlit as st

from backend.models import Donation, Claim, User
from backend.db import get_supabase_client
from config import SUPABASE_URL, SUPABASE_KEY

logger = logging.getLogger(__name__)

# Fallback in-memory storage when DB credentials are missing or unavailable
_in_memory_donations: List[dict] = []
_in_memory_claims: List[dict] = []
_in_memory_users: List[dict] = []


def _is_db_configured() -> bool:
    """Check if Supabase credentials are present."""
    return bool(SUPABASE_URL and SUPABASE_KEY)


@st.cache_data(ttl=60)
def get_all_donations(status_filter: Optional[str] = None) -> List[dict]:
    """Retrieve all food donations from Supabase (or fallback in-memory)."""
    if _is_db_configured():
        try:
            client = get_supabase_client()
            query = client.table("donations").select("*")
            if status_filter:
                query = query.eq("status", status_filter)
            res = query.execute()
            return res.data or []
        except Exception as e:
            logger.error(f"Error fetching donations from Supabase: {e}")

    if status_filter:
        return [d for d in _in_memory_donations if d.get("status") == status_filter]

    return _in_memory_donations


@st.cache_data(ttl=60)
def get_donation(donation_id: str) -> Optional[dict]:
    """Retrieve donation details by ID."""
    if _is_db_configured():
        try:
            client = get_supabase_client()
            res = client.table("donations").select("*").eq("id", donation_id).execute()
            if res.data:
                return res.data[0]
        except Exception as e:
            logger.error(f"Error fetching donation from Supabase: {e}")

    for d in _in_memory_donations:
        if d.get("id") == donation_id:
            return d

    return None


def _invalidate_donation_caches():
    """Clear caches that depend on donation data."""
    get_all_donations.clear()
    get_donation.clear()


def _invalidate_claim_caches():
    """Clear caches that depend on claim data."""
    get_all_claims.clear()
    get_claims_for_recipient.clear()
    get_users_by_role.clear()


def _invalidate_user_caches():
    """Clear caches that depend on user data."""
    get_all_users.clear()
    get_user.clear()


def _invalidate_analytics_caches():
    """Clear caches that depend on analytics data."""
    get_analytics_summary.clear()


def create_donation(donation: Donation) -> dict:
    """Insert a new food listing into Supabase (or fallback in-memory)."""
    data = donation.model_dump(exclude_none=True)

    if isinstance(data.get("expiry_time"), datetime):
        data["expiry_time"] = data["expiry_time"].isoformat()

    if _is_db_configured():
        try:
            client = get_supabase_client()
            res = client.table("donations").insert(data).execute()
            if res.data:
                return res.data[0]
        except Exception as e:
            logger.error(f"Error creating donation in Supabase: {e}")

    if not data.get("id"):
        data["id"] = f"don_{len(_in_memory_donations) + 1}"

    _in_memory_donations.append(data)
    _invalidate_donation_caches()
    _invalidate_analytics_caches()
    return data


def claim_donation(donation_id: str, recipient_id: str, quantity_kg: float) -> dict:
    """Claim a donation listing for a recipient food bank."""
    # FS-2.2: Claim validation
    donation = get_donation(donation_id)
    if not donation:
        raise ValueError("Donation listing not found.")

    available_qty = donation.get("quantity_kg", 0.0)
    if quantity_kg > available_qty:
        raise ValueError(f"Requested quantity ({quantity_kg}kg) exceeds available quantity ({available_qty}kg).")

    claim_payload = {
        "donation_id": donation_id,
        "recipient_id": recipient_id,
        "allocated_quantity_kg": quantity_kg,
        "status": "PENDING"
    }

    if _is_db_configured():
        try:
            client = get_supabase_client()
            # Omit ID so Supabase uses its own default UUID generator
            claim_res = client.table("claims").insert(claim_payload).execute()

            # Update donation status to MATCHED
            client.table("donations").update(
                {"status": "MATCHED"}
            ).eq("id", donation_id).execute()

            _invalidate_donation_caches()
            _invalidate_claim_caches()

            if claim_res.data:
                return claim_res.data[0]

        except Exception as e:
            logger.error(f"Error executing claim in Supabase: {e}")

    claim_payload["id"] = f"claim_{len(_in_memory_claims) + 1}"
    _in_memory_claims.append(claim_payload)

    for d in _in_memory_donations:
        if d.get("id") == donation_id:
            d["status"] = "MATCHED"
            break

    _invalidate_donation_caches()
    _invalidate_claim_caches()
    _invalidate_analytics_caches()

    return claim_payload


def create_user(user: User) -> dict:
    """Insert a new user (Donor, Recipient, or Logistics)."""
    data = user.model_dump(exclude_none=True)

    if _is_db_configured():
        try:
            client = get_supabase_client()
            res = client.table("users").insert(data).execute()
            if res.data:
                return res.data[0]
        except Exception as e:
            logger.error(f"Error creating user in Supabase: {e}")

    if not data.get("id"):
        data["id"] = f"user_{len(_in_memory_users) + 1}"

    _in_memory_users.append(data)
    return data


@st.cache_data(ttl=60)
def get_all_users() -> List[dict]:
    """Retrieve all users."""
    if _is_db_configured():
        try:
            client = get_supabase_client()
            res = client.table("users").select("*").execute()
            return res.data or []
        except Exception as e:
            logger.error(f"Error fetching users from Supabase: {e}")

    return _in_memory_users


@st.cache_data(ttl=60)
def get_user(user_id: str) -> Optional[dict]:
    """Retrieve user details by ID."""
    if _is_db_configured():
        try:
            client = get_supabase_client()
            res = client.table("users").select("*").eq("id", user_id).execute()
            if res.data:
                return res.data[0]
        except Exception as e:
            logger.error(f"Error fetching user from Supabase: {e}")

    for u in _in_memory_users:
        if u.get("id") == user_id:
            return u

    return None


@st.cache_data(ttl=60)
def get_users_by_role(role: str) -> List[dict]:
    """Retrieve users filtered by role (DONOR, RECIPIENT, LOGISTICS)."""
    if _is_db_configured():
        try:
            client = get_supabase_client()
            res = client.table("users").select("*").eq("role", role).execute()
            return res.data or []
        except Exception as e:
            logger.error(f"Error fetching users by role: {e}")

    return [u for u in _in_memory_users if u.get("role") == role]


@st.cache_data(ttl=60)
def get_claims_for_recipient(recipient_id: str) -> List[dict]:
    """Retrieve all claims made by a specific recipient."""
    if _is_db_configured():
        try:
            client = get_supabase_client()
            res = client.table("claims").select("*").eq("recipient_id", recipient_id).execute()
            return res.data or []
        except Exception as e:
            logger.error(f"Error fetching claims for recipient: {e}")

    return [c for c in _in_memory_claims if c.get("recipient_id") == recipient_id]


def update_claim_status(claim_id: str, status: str) -> Optional[dict]:
    """Update the status of a claim (e.g. PENDING, IN_TRANSIT, COMPLETED)."""
    if _is_db_configured():
        try:
            client = get_supabase_client()
            res = client.table("claims").update({"status": status}).eq("id", claim_id).execute()
            _invalidate_claim_caches()
            _invalidate_analytics_caches()
            if res.data:
                return res.data[0]
        except Exception as e:
            logger.error(f"Error updating claim status in Supabase: {e}")

    for c in _in_memory_claims:
        if c.get("id") == claim_id:
            c["status"] = status
            _invalidate_claim_caches()
            _invalidate_analytics_caches()
            return c

    return None


@st.cache_data(ttl=60)
def get_all_claims() -> List[dict]:
    """Retrieve all claims across all recipients."""
    if _is_db_configured():
        try:
            client = get_supabase_client()
            res = client.table("claims").select("*").execute()
            return res.data or []
        except Exception as e:
            logger.error(f"Error fetching all claims from Supabase: {e}")

    return _in_memory_claims


def approve_claim(claim_id: str) -> Optional[dict]:
    """Approve a pending claim (admin action)."""
    return update_claim_status(claim_id, "APPROVED")


def reject_claim(claim_id: str) -> Optional[dict]:
    """Reject a pending claim (admin action)."""
    return update_claim_status(claim_id, "REJECTED")


def delete_donation(donation_id: str) -> bool:
    """Remove a donation listing entirely (admin action)."""
    if _is_db_configured():
        try:
            client = get_supabase_client()
            client.table("donations").delete().eq("id", donation_id).execute()
            _invalidate_donation_caches()
            _invalidate_analytics_caches()
            return True
        except Exception as e:
            logger.error(f"Error deleting donation from Supabase: {e}")

    global _in_memory_donations
    for i, d in enumerate(_in_memory_donations):
        if d.get("id") == donation_id:
            _in_memory_donations.pop(i)
            _invalidate_donation_caches()
            _invalidate_analytics_caches()
            return True

    return False


@st.cache_data(ttl=60)
def get_analytics_summary() -> dict:
    """Return aggregated KPIs for dashboard."""
    donations = get_all_donations()

    total_rescued_kg = sum(
        d.get("quantity_kg", 0.0)
        for d in donations
        if d.get("status") in ["MATCHED", "DELIVERED"]
    )

    total_donated_kg = sum(
        d.get("quantity_kg", 0.0)
        for d in donations
    )

    return {
        "total_donations": len(donations),
        "active_listings": len([
            d for d in donations
            if d.get("status") == "AVAILABLE"
        ]),
        "total_rescued_kg": total_rescued_kg,
        "total_donated_kg": total_donated_kg,
        "meals_provided": int(total_rescued_kg * 2.5),
        "co2_saved_kg": round(total_rescued_kg * 2.5, 2)
    }
