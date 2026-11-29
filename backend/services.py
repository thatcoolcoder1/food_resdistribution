
from typing import List, Optional
from datetime import datetime
import logging
import hashlib
import secrets

from backend.models import Donation, Claim, User, LoginRequest
from backend.db import get_supabase_client
from config import SUPABASE_URL, SUPABASE_KEY

logger = logging.getLogger(__name__)

# Fallback in-memory storage when DB credentials are missing or unavailable
_in_memory_donations: List[dict] = []
_in_memory_claims: List[dict] = []
_in_memory_users: List[dict] = []

# Cache for subscriptions that were updated but DB column is missing
_pending_subscriptions: dict = {}  # user_id -> {"subscription_status": "paid", ...}


def hash_password(password: str) -> str:
    """Hash a password using SHA-256 with a salt."""
    salt = secrets.token_hex(16)
    return hashlib.sha256((password + salt).encode()).hexdigest() + ":" + salt


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a password against its hash."""
    if not password_hash or ":" not in password_hash:
        return False
    hash_part, salt = password_hash.split(":", 1)
    return hashlib.sha256((password + salt).encode()).hexdigest() == hash_part


def authenticate_user(email: str, password: str, role: str) -> Optional[dict]:
    """Authenticate a user by email, password, and role."""
    users = get_all_users()
    for user in users:
        user_email = user.get("contact_email")
        if (user_email and user_email.lower() == email.lower() and
            user.get("role") == role.upper() and
            user.get("password_hash") and
            verify_password(password, user["password_hash"])):
            return user
    return None


def _is_db_configured() -> bool:
    """Check if Supabase credentials are present."""
    return bool(SUPABASE_URL and SUPABASE_KEY)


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


def get_donation(donation_id: str) -> Optional[dict]:
    """Retrieve a single donation by ID."""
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
    return data


def check_subscription_active(user_id: str) -> tuple[bool, str]:
    """Check if a user has an active paid subscription.

    Handles missing subscription columns in Supabase gracefully by checking
    if the key exists in the user dict before reading the value.
    """
    user = get_user(user_id)
    if not user:
        return False, "User not found"

    # Check if subscription_status column exists (handles missing columns in Supabase)
    sub_status = user.get("subscription_status", "unsubscribed") if "subscription_status" in user else "unsubscribed"
    sub_expiry = user.get("subscription_expiry") if "subscription_expiry" in user else None

    if sub_status != "paid":
        return False, "No active subscription. Subscribe for ₹999 to claim donations."

    if sub_expiry:
        from datetime import datetime, timezone
        try:
            expiry = datetime.fromisoformat(str(sub_expiry).replace("Z", "+00:00"))
            now = datetime.now(timezone.utc)
            if expiry < now:
                return False, "Subscription expired. Renew for ₹999 to claim donations."
        except Exception:
            pass

    return True, "Active subscription"


SUBSCRIPTION_PRICE_INR = 999
SUBSCRIPTION_DURATION_DAYS = 30


def check_subscription_columns_exist() -> dict:
    """Check if subscription columns exist in Supabase.

    Returns a dict with column status and any issues found.
    Useful for diagnostics when subscription paywall isn't working.
    """
    if not _is_db_configured():
        return {"status": "in_memory", "note": "Using in-memory storage mode"}

    try:
        client = get_supabase_client()
        # Try to select the subscription columns
        res = client.table("users").select("id,subscription_status,subscription_expiry,subscription_plan").limit(1).execute()

        if res.data:
            # Check if subscription_status column exists
            first_user = res.data[0] if res.data else {}
            has_status = "subscription_status" in first_user
            has_expiry = "subscription_expiry" in first_user
            has_plan = "subscription_plan" in first_user

            return {
                "status": "ok" if (has_status and has_plan) else "partial",
                "subscription_status_column": has_status,
                "subscription_expiry_column": has_expiry,
                "subscription_plan_column": has_plan,
                "note": "Missing subscription columns in database" if not (has_status and has_plan) else "All columns present"
            }
        return {"status": "error", "note": "Could not query users table"}
    except Exception as e:
        return {
            "status": "error",
            "error": str(e),
            "note": "Subscription columns may be missing from users table"
        }


def subscribe_user(user_id: str, plan: str = "basic", months: int = 1) -> dict:
    """Activate a paid subscription for a user (simulated ₹999 payment).

    Sets subscription_status to 'paid' and an expiry date `months` months out.
    Returns the updated user dict.
    Stores updates in _pending_subscriptions cache when DB is unavailable or
    missing columns.
    """
    from datetime import datetime, timedelta, timezone

    now = datetime.now(timezone.utc)
    new_expiry = now + timedelta(days=SUBSCRIPTION_DURATION_DAYS * months)

    update = {
        "subscription_status": "paid",
        "subscription_plan": plan,
        "subscription_expiry": new_expiry.isoformat(),
    }

    # Always store in pending subscriptions cache for immediate visibility
    _pending_subscriptions[user_id] = update.copy()

    if _is_db_configured():
        try:
            client = get_supabase_client()
            res = client.table("users").update(update).eq("id", user_id).execute()
            if res.data:
                return res.data[0]
        except Exception as e:
            logger.error(f"Error updating subscription in Supabase: {e}")

    # Return user with subscription info from cache
    user = get_user(user_id)
    if user:
        return user

    # User not found - this shouldn't happen in normal flow
    # but return the update dict for debugging
    update["id"] = user_id
    return update


def claim_donation(donation_id: str, recipient_id: str, quantity_kg: float) -> dict:
    """Claim a donation listing for a recipient food bank."""
    # Subscription paywall check
    sub_active, sub_message = check_subscription_active(recipient_id)
    if not sub_active:
        raise PermissionError(sub_message)

    claim_payload = {
        "donation_id": donation_id,
        "recipient_id": recipient_id,
        "allocated_quantity_kg": quantity_kg,
        "status": "PENDING"
    }

    if _is_db_configured():
        try:
            client = get_supabase_client()
            claim_res = client.table("claims").insert(claim_payload).execute()

            # Update donation status to MATCHED
            client.table("donations").update(
                {"status": "MATCHED"}
            ).eq("id", donation_id).execute()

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


def get_all_users() -> List[dict]:
    """Retrieve all users.

    Ensures subscription fields have defaults if columns are missing from DB.
    Also merges pending subscription cache for recently updated subscriptions.
    """
    if _is_db_configured():
        try:
            client = get_supabase_client()
            res = client.table("users").select("*").execute()
            users = res.data or []
            # Ensure subscription fields have defaults for each user
            for user in users:
                if "subscription_status" not in user:
                    user["subscription_status"] = "unsubscribed"
                if "subscription_expiry" not in user:
                    user["subscription_expiry"] = None
                if "subscription_plan" not in user:
                    user["subscription_plan"] = "basic"
                # Merge pending subscription cache overrides
                user_id = user.get("id")
                if user_id and user_id in _pending_subscriptions:
                    user.update(_pending_subscriptions[user_id])
            return users
        except Exception as e:
            logger.error(f"Error fetching users from Supabase: {e}")

    # For in-memory mode, also merge pending subscriptions
    result = []
    for u in _in_memory_users:
        user_copy = u.copy()
        user_id = u.get("id")
        if user_id and user_id in _pending_subscriptions:
            user_copy.update(_pending_subscriptions[user_id])
        result.append(user_copy)
    return result


def get_user(user_id: str) -> Optional[dict]:
    """Retrieve user details by ID.

    Ensures subscription fields have defaults if columns are missing from DB.
    Also checks pending subscription cache for recently updated subscriptions.
    """
    if _is_db_configured():
        try:
            client = get_supabase_client()
            res = client.table("users").select("*").eq("id", user_id).execute()
            if res.data:
                user = res.data[0]
                # Ensure subscription fields have defaults if columns are missing
                if "subscription_status" not in user:
                    user["subscription_status"] = "unsubscribed"
                if "subscription_expiry" not in user:
                    user["subscription_expiry"] = None
                if "subscription_plan" not in user:
                    user["subscription_plan"] = "basic"
                # Merge pending subscription cache overrides
                if user_id in _pending_subscriptions:
                    user.update(_pending_subscriptions[user_id])
                return user
        except Exception as e:
            logger.error(f"Error fetching user from Supabase: {e}")

    # In-memory mode - check in-memory users with pending subscription cache
    for u in _in_memory_users:
        if u.get("id") == user_id:
            user = u.copy()
            if user_id in _pending_subscriptions:
                user.update(_pending_subscriptions[user_id])
            # Ensure subscription fields have defaults
            if "subscription_status" not in user:
                user["subscription_status"] = "unsubscribed"
            if "subscription_expiry" not in user:
                user["subscription_expiry"] = None
            if "subscription_plan" not in user:
                user["subscription_plan"] = "basic"
            return user

    # User not found in DB or memory, but check pending subscriptions cache
    # This handles the case where a user subscribed but DB update failed
    if user_id in _pending_subscriptions:
        user = {"id": user_id}
        user.update(_pending_subscriptions[user_id])
        # Set defaults
        if "subscription_status" not in user:
            user["subscription_status"] = "unsubscribed"
        if "subscription_expiry" not in user:
            user["subscription_expiry"] = None
        if "subscription_plan" not in user:
            user["subscription_plan"] = "basic"
        return user

    return None


def get_users_by_role(role: str) -> List[dict]:
    """Retrieve users filtered by role (DONOR, RECIPIENT, LOGISTICS).

    Ensures subscription fields have defaults if columns are missing from DB.
    Also merges pending subscription cache for recently updated subscriptions.
    """
    if _is_db_configured():
        try:
            client = get_supabase_client()
            res = client.table("users").select("*").eq("role", role).execute()
            users = res.data or []
            # Ensure subscription fields have defaults for each user
            for user in users:
                if "subscription_status" not in user:
                    user["subscription_status"] = "unsubscribed"
                if "subscription_expiry" not in user:
                    user["subscription_expiry"] = None
                if "subscription_plan" not in user:
                    user["subscription_plan"] = "basic"
                # Merge pending subscription cache overrides
                user_id = user.get("id")
                if user_id and user_id in _pending_subscriptions:
                    user.update(_pending_subscriptions[user_id])
            return users
        except Exception as e:
            logger.error(f"Error fetching users by role: {e}")

    # In-memory mode - filter and add defaults
    result = []
    for u in _in_memory_users:
        if u.get("role") == role:
            user = u.copy()
            if u.get("id") and u.get("id") in _pending_subscriptions:
                user.update(_pending_subscriptions[u.get("id")])
            # Ensure subscription fields have defaults
            if "subscription_status" not in user:
                user["subscription_status"] = "unsubscribed"
            if "subscription_expiry" not in user:
                user["subscription_expiry"] = None
            if "subscription_plan" not in user:
                user["subscription_plan"] = "basic"
            result.append(user)
    return result


def get_all_claims() -> List[dict]:
    """Retrieve all claims."""
    if _is_db_configured():
        try:
            client = get_supabase_client()
            res = client.table("claims").select("*").execute()
            return res.data or []
        except Exception as e:
            logger.error(f"Error fetching claims from Supabase: {e}")

    return _in_memory_claims


def update_claim_status(claim_id: str, status: str) -> Optional[dict]:
    """Update a claim's status."""
    if _is_db_configured():
        try:
            client = get_supabase_client()
            res = client.table("claims").update({"status": status}).eq("id", claim_id).execute()
            if res.data:
                return res.data[0]
        except Exception as e:
            logger.error(f"Error updating claim status: {e}")

    for c in _in_memory_claims:
        if c.get("id") == claim_id:
            c["status"] = status
            return c
    return None


def delete_donation(donation_id: str) -> bool:
    """Delete a donation listing."""
    if _is_db_configured():
        try:
            client = get_supabase_client()
            res = client.table("donations").delete().eq("id", donation_id).execute()
            return True
        except Exception as e:
            logger.error(f"Error deleting donation: {e}")

    global _in_memory_donations
    _in_memory_donations = [d for d in _in_memory_donations if d.get("id") != donation_id]
    return True


def approve_claim(claim_id: str) -> Optional[dict]:
    """Approve a claim (set status to APPROVED)."""
    return update_claim_status(claim_id, "APPROVED")


def reject_claim(claim_id: str) -> Optional[dict]:
    """Reject a claim (set status to REJECTED)."""
    return update_claim_status(claim_id, "REJECTED")


def login_user(email: str, password: str, role: str) -> Optional[dict]:
    """Login a user with email, password, and role. Returns user dict if successful."""
    user = authenticate_user(email, password, role)
    if user:
        return {
            "id": user["id"],
            "name": user["name"],
            "role": user["role"],
            "email": user.get("contact_email"),
            "address": user.get("address"),
            "latitude": user.get("latitude"),
            "longitude": user.get("longitude"),
        }
    return None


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
        "total_donated_kg": total_donated_kg,
        "total_rescued_kg": total_rescued_kg,
        "meals_provided": int(total_rescued_kg * 2.5),
        "co2_saved_kg": round(total_rescued_kg * 2.5, 2)
    }
