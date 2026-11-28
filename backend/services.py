from typing import List, Optional
from backend.models import Donation, Claim, User

# In-memory fallback dataset for rapid testing without DB connection
_in_memory_donations: List[dict] = []
_in_memory_claims: List[dict] = []
_in_memory_users: List[dict] = []

def create_user(user: User) -> dict:
    """Insert a new user (Donor, Recipient, or Logistics)."""
    data = user.model_dump()
    if not data.get("id"):
        data["id"] = f"usr_{len(_in_memory_users) + 1}"
    _in_memory_users.append(data)
    return data

def get_all_users() -> List[dict]:
    """Retrieve all users."""
    return _in_memory_users

def get_all_donations(status_filter: Optional[str] = None) -> List[dict]:
    """Retrieve all food donations (supports status filter)."""
    if status_filter:
        return [d for d in _in_memory_donations if d.get("status") == status_filter]
    return _in_memory_donations

def create_donation(donation: Donation) -> dict:
    """Insert a new food listing."""
    data = donation.model_dump()
    if not data.get("id"):
        data["id"] = f"don_{len(_in_memory_donations) + 1}"
    _in_memory_donations.append(data)
    return data

def claim_donation(donation_id: str, recipient_id: str, quantity_kg: float) -> dict:
    """Claim a donation listing for a recipient food bank."""
    claim_data = {
        "id": f"claim_{len(_in_memory_claims) + 1}",
        "donation_id": donation_id,
        "recipient_id": recipient_id,
        "allocated_quantity_kg": quantity_kg,
        "status": "PENDING"
    }
    _in_memory_claims.append(claim_data)

    # Update donation status
    for d in _in_memory_donations:
        if d.get("id") == donation_id:
            d["status"] = "MATCHED"
            break

    return claim_data

def get_analytics_summary() -> dict:
    """Return aggregated KPIs for dashboard."""
    total_rescued_kg = sum(d["quantity_kg"] for d in _in_memory_donations if d.get("status") in ["MATCHED", "DELIVERED"])
    return {
        "total_donations": len(_in_memory_donations),
        "active_listings": len([d for d in _in_memory_donations if d.get("status") == "AVAILABLE"]),
        "total_rescued_kg": total_rescued_kg,
        "meals_provided": int(total_rescued_kg * 2.5),
        "co2_saved_kg": round(total_rescued_kg * 2.5, 2)
    }
