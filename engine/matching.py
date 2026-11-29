from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import List, Optional

from backend.services import get_all_donations, get_user, get_users_by_role
from engine.urgency import compute_urgency_score, compute_urgency_category_legacy
from engine.category_matching import (
    compute_category_match,
    get_recipient_category_preferences,
    get_recipient_storage_capability,
    STORAGE_COMPATIBILITY,
)
from utils.geo import haversine_distance

# Categories a recipient can be matched against. Anything outside this set is
# treated as an unusable listing rather than being scored.
VALID_FOOD_CATEGORIES = {"Prepared", "Produce", "Bakery", "Dairy", "Other"}

# Recipient account states that mean they cannot receive food right now.
UNAVAILABLE_RECIPIENT_STATUSES = {"SUSPENDED", "INACTIVE", "PAUSED", "PENDING", "DISABLED"}

# Minimum preference weight a category needs for the recipient to accept it.
MIN_CATEGORY_PREFERENCE = 0.0


def is_recipient_available(recipient: Optional[dict]) -> bool:
    """True only if this recipient can receive food right now."""
    if not recipient or not recipient.get("id"):
        return False

    # Must actually be a recipient (donors/logistics cannot claim food).
    if recipient.get("role") != "RECIPIENT":
        return False

    # Explicit availability flags win if present.
    if recipient.get("is_available") is False:
        return False
    if recipient.get("is_active") is False:
        return False

    status = str(recipient.get("status") or "").upper()
    if status in UNAVAILABLE_RECIPIENT_STATUSES:
        return False

    return True


def get_unsuitable_category_reason(donation: dict, recipient: dict) -> Optional[str]:
    """
    Return a human-readable reason the listing is unsuitable for this recipient,
    or None if the listing should be scored.
    """
    category = donation.get("food_category")

    # 1. Unknown / malformed category
    if category not in VALID_FOOD_CATEGORIES:
        return f"Unknown food category: {category}"

    # 2. Recipient explicitly excludes this category
    excluded = {str(c).strip().lower() for c in (recipient.get("excluded_categories") or [])}
    if category.lower() in excluded:
        return f"Recipient excludes {category}"

    # 3. Recipient's stated preferences put this category at zero
    prefs = recipient.get("category_preferences") or {}
    if prefs:
        weight = prefs.get(category)
        if weight is not None and float(weight) <= MIN_CATEGORY_PREFERENCE:
            return f"Recipient does not accept {category}"

    # 4. Storage cannot accommodate the listing
    storage_cap = get_recipient_storage_capability(recipient)
    storage_needed = donation.get("storage_type", "Room Temp")
    if STORAGE_COMPATIBILITY.get(storage_cap, {}).get(storage_needed, 0.0) <= 0.0:
        return f"Recipient cannot store {storage_needed} (capability: {storage_cap})"

    return None


def get_ranked_matches_for_recipient(
    recipient_id: str,
    recipient_role: Optional[str] = None,
    food_categories: Optional[List[str]] = None,
    status_filter: Optional[str] = "AVAILABLE",
    excluded_reasons: Optional[List[dict]] = None
) -> list:
    """
    Ranking engine with urgency scoring, category matching and filtering.

    Excludes:
    - unavailable recipients (invalid id, non-recipient role, suspended/inactive)
    - unsuitable food (unknown categories, excluded/zero-preference categories,
      storage the recipient cannot handle, expired or out-of-stock listings)

    If `excluded_reasons` is provided, one entry per skipped listing is appended
    describing why it was filtered out (useful for UI transparency/tests).
    """
    # --- Recipient availability filter ---
    recipient = get_user(recipient_id) or {}
    if not is_recipient_available(recipient):
        return []

    if recipient_role and recipient.get("role") != recipient_role:
        return []

    # --- Retrieve candidate donations by status ---
    all_donations = get_all_donations(status_filter=status_filter)

    # --- Optional caller-supplied category allow-list ---
    if food_categories:
        allowed = {c for c in food_categories}
        all_donations = [d for d in all_donations if d.get("food_category") in allowed]

    # Recipient location from profile, with fallback default
    location = recipient.get("location")
    if isinstance(location, (list, tuple)) and len(location) == 2:
        rec_lat, rec_lon = location
    else:
        rec_lat = recipient.get("latitude", 3.14)
        rec_lon = recipient.get("longitude", 101.69)

    results = []
    for d in all_donations:
        # --- Out-of-stock / non-positive quantity ---
        if float(d.get("quantity_kg") or 0) <= 0:
            if excluded_reasons is not None:
                excluded_reasons.append({
                    "donation_id": d.get("id"),
                    "food_name": d.get("food_name"),
                    "reason": "No quantity available"
                })
            continue

        # --- Unsuitable category / storage filter ---
        reason = get_unsuitable_category_reason(d, recipient)
        if reason:
            if excluded_reasons is not None:
                excluded_reasons.append({
                    "donation_id": d.get("id"),
                    "food_name": d.get("food_name"),
                    "reason": reason
                })
            continue

        dist = haversine_distance(rec_lat, rec_lon, d["latitude"], d["longitude"])

        # Use enhanced urgency scoring
        urgency_result = compute_urgency_score(
            d["expiry_time"],
            d.get("storage_type", "Room Temp"),
            d.get("food_category", "Other")
        )
        urgency_category = urgency_result["category"]
        urgency_score = urgency_result["score"]  # 0-100 scale

        # --- Expired listings are not matchable ---
        if urgency_result["hours_remaining"] <= 0:
            if excluded_reasons is not None:
                excluded_reasons.append({
                    "donation_id": d.get("id"),
                    "food_name": d.get("food_name"),
                    "reason": "Already expired"
                })
            continue

        # Category matching
        category_match = compute_category_match(
            d.get("food_category", "Other"),
            d.get("storage_type", "Room Temp"),
            recipient
        )
        category_score = category_match.compatibility_score  # 0-1 scale

        # Enhanced scoring formula:
        # - Distance factor (closer = higher score): weight 20%
        # - Urgency factor (more urgent = higher score): weight 40%
        # - Category match factor: weight 25%
        # - Quantity factor (more food = higher score): weight 15%
        distance_score = (1.0 / (dist + 1)) * 20  # Max 20 points
        urgency_score_normalized = (urgency_score / 100.0) * 40  # Max 40 points
        category_score_normalized = category_score * 25  # Max 25 points
        quantity_score = min(d.get("quantity_kg", 0) / 100.0, 1.0) * 15  # Max 15 points

        total_score = distance_score + urgency_score_normalized + category_score_normalized + quantity_score
        match_score = min(total_score / 100.0, 1.0)  # Normalize to 0-1

        results.append({
            "donation": d,
            "recipient_id": recipient_id,
            "match_score": round(match_score, 3),
            "urgency_level": urgency_category,
            "urgency_score": urgency_score,
            "hours_remaining": urgency_result["hours_remaining"],
            "distance_km": round(dist, 2),
            "urgency_factors": urgency_result["factors"],
            "category_match_score": round(category_score, 3),
            "category_match_notes": category_match.notes,
            "storage_compatible": category_match.storage_compatible,
            "nutritional_balance": category_match.nutritional_balance
        })

    return sorted(results, key=lambda x: x["match_score"], reverse=True)


def get_category_based_recommendations(recipient_id: str, top_n: int = 5) -> list:
    """Get recommendations based purely on category matching (for diversity)."""
    from engine.category_matching import get_category_recommendations
    all_donations = get_all_donations(status_filter="AVAILABLE")
    recipient = get_user(recipient_id) or {}
    return get_category_recommendations(recipient, all_donations, top_n)


@dataclass
class LogisticsMatchResult:
    """Structured result for a single ranked match ready for logistics dispatch."""
    donation_id: str
    food_name: str
    quantity_kg: float
    food_category: str
    storage_type: str
    urgency_level: str
    urgency_score: float  # 0-100
    hours_remaining: float
    distance_km: float
    match_score: float  # 0-1
    recipient_name: str
    recipient_id: str
    donor_name: str
    pickup_address: str
    pickup_lat: float
    pickup_lon: float
    delivery_lat: float
    delivery_lon: float
    category_match_score: float  # 0-1
    storage_compatible: bool
    notes: List[str]
    recommended_action: str  # "IMMEDIATE", "TODAY", "THIS_WEEK", "ASAP"


def get_logistics_matching_report(
    recipient_id: str,
    top_n: int = 10,
    include_unmatched: bool = False,
) -> List[LogisticsMatchResult]:
    """
    Generate a structured logistics dispatch report from ranked matches
    for a given recipient.

    Returns a list of LogisticsMatchResult dataclass instances, one per
    ranked match, containing all fields a logistics coordinator needs to
    plan pickup/delivery routes — no template rendering, pure data.

    If include_unmatched=True, also include listings that were filtered out
    with their exclusion reasons, for audit/debug purposes.
    """
    from engine.category_matching import get_recipient_category_preferences

    recipient = get_user(recipient_id) or {}
    if not recipient.get("id"):
        return []

    # Get ranked matches (already filters unavailable/unsuited)
    all_matches = get_ranked_matches_for_recipient(
        recipient_id=recipient_id,
        recipient_role="RECIPIENT",
    )
    matches = all_matches[:top_n]

    results: List[LogisticsMatchResult] = []

    for match in matches:
        don = match["donation"]
        urgency_result = compute_urgency_score(
            don["expiry_time"],
            don.get("storage_type", "Room Temp"),
            don.get("food_category", "Other"),
        )
        category_match = compute_category_match(
            don.get("food_category", "Other"),
            don.get("storage_type", "Room Temp"),
            recipient,
        )

        # Determine recommended action from urgency
        urgency = urgency_result["category"]
        hours = urgency_result["hours_remaining"]
        if hours <= 2:
            action = "IMMEDIATE"
        elif hours <= 24:
            action = "TODAY"
        elif hours <= 72:
            action = "THIS_WEEK"
        else:
            action = "ASAP"

        result = LogisticsMatchResult(
            donation_id=don["id"],
            food_name=don["food_name"],
            quantity_kg=don["quantity_kg"],
            food_category=don["food_category"],
            storage_type=don["storage_type"],
            urgency_level=urgency,
            urgency_score=urgency_result["score"],
            hours_remaining=urgency_result["hours_remaining"],
            distance_km=match["distance_km"],
            match_score=match["match_score"],
            recipient_name=recipient.get("name", "Unknown Recipient"),
            recipient_id=recipient.get("id", recipient_id),
            donor_name=don.get("donor_name", "Unknown Donor"),
            pickup_address=recipient.get("address", "Unknown address"),
            pickup_lat=recipient.get("latitude", 0.0),
            pickup_lon=recipient.get("longitude", 0.0),
            delivery_lat=don["latitude"],
            delivery_lon=don["longitude"],
            category_match_score=category_match.compatibility_score,
            storage_compatible=category_match.storage_compatible,
            notes=category_match.notes + [
                f"Urgency: {match.get('urgency_factors', {}).get('base_urgency', 'N/A')}"
            ],
            recommended_action=action,
        )
        results.append(result)

    # Sort by match_score descending (already sorted, but ensure)
    results.sort(key=lambda x: x.match_score, reverse=True)

    return results
