from datetime import datetime
from typing import Tuple, Union

# Storage type multipliers - frozen items have more time, room temp items expire faster
STORAGE_URGENCY_MULTIPLIER = {
    "Frozen": 0.3,        # Frozen items last much longer
    "Refrigerated": 0.6,  # Refrigerated items last moderately longer
    "Room Temp": 1.0,     # Room temp items expire at normal rate
}

# Food category base urgency (some categories spoil faster)
CATEGORY_BASE_URGENCY = {
    "Prepared": 1.2,      # Prepared meals spoil fastest
    "Dairy": 1.1,         # Dairy products spoil quickly
    "Produce": 1.0,       # Fresh produce - baseline
    "Bakery": 0.9,        # Bakery items last a bit longer
    "Other": 1.0,         # Unknown category - baseline
}

# Thresholds in hours for urgency categories
URGENCY_THRESHOLDS = {
    "CRITICAL": 2,    # Less than 2 hours
    "HIGH": 6,        # Less than 6 hours
    "MEDIUM": 12,     # Less than 12 hours
    "LOW": 24,        # Less than 24 hours
    "NORMAL": float('inf'),  # More than 24 hours
}


def _parse_expiry_time(expiry_time: Union[datetime, str]) -> datetime:
    """Parse expiry time from string or return datetime as-is."""
    if isinstance(expiry_time, str):
        # Handle ISO format strings from database (with or without timezone)
        return datetime.fromisoformat(expiry_time.replace('Z', '+00:00'))
    return expiry_time


def compute_hours_until_expiry(expiry_time: Union[datetime, str]) -> float:
    """Calculate hours remaining until expiry."""
    expiry_dt = _parse_expiry_time(expiry_time)
    now = datetime.now(expiry_dt.tzinfo) if expiry_dt.tzinfo else datetime.now()
    delta = (expiry_dt - now).total_seconds() / 3600
    return max(0, delta)  # Don't return negative values


def get_urgency_category(hours_remaining: float) -> str:
    """Get urgency category based on hours remaining."""
    if hours_remaining < URGENCY_THRESHOLDS["CRITICAL"]:
        return "CRITICAL"
    elif hours_remaining < URGENCY_THRESHOLDS["HIGH"]:
        return "HIGH"
    elif hours_remaining < URGENCY_THRESHOLDS["MEDIUM"]:
        return "MEDIUM"
    elif hours_remaining < URGENCY_THRESHOLDS["LOW"]:
        return "LOW"
    else:
        return "NORMAL"


def compute_urgency_score(
    expiry_time: Union[datetime, str],
    storage_type: str = "Room Temp",
    food_category: str = "Other"
) -> dict:
    """
    Calculate comprehensive expiry urgency score.

    Returns a dict with:
    - score: numeric score 0-100 (higher = more urgent)
    - category: urgency category label
    - hours_remaining: hours until expiry
    - factors: dict of contributing factors for transparency
    """
    hours_remaining = compute_hours_until_expiry(expiry_time)

    # Get multipliers
    storage_mult = STORAGE_URGENCY_MULTIPLIER.get(storage_type, 1.0)
    category_mult = CATEGORY_BASE_URGENCY.get(food_category, 1.0)

    # Base urgency: inverse of hours remaining (capped)
    # Using a curve that gives higher scores as time runs out
    if hours_remaining <= 0:
        base_urgency = 100.0
    elif hours_remaining <= 1:
        base_urgency = 90.0 + (1.0 - hours_remaining) * 10.0
    elif hours_remaining <= 2:
        base_urgency = 75.0 + (2.0 - hours_remaining) * 15.0
    elif hours_remaining <= 6:
        base_urgency = 50.0 + (6.0 - hours_remaining) * 6.25
    elif hours_remaining <= 12:
        base_urgency = 30.0 + (12.0 - hours_remaining) * 3.33
    elif hours_remaining <= 24:
        base_urgency = 15.0 + (24.0 - hours_remaining) * 1.25
    else:
        base_urgency = max(0, 15.0 - (hours_remaining - 24) * 0.3)

    # Apply multipliers
    adjusted_score = base_urgency * storage_mult * category_mult

    # Cap at 100
    final_score = min(100.0, max(0.0, adjusted_score))

    category = get_urgency_category(hours_remaining)

    return {
        "score": round(final_score, 1),
        "category": category,
        "hours_remaining": round(hours_remaining, 1),
        "factors": {
            "base_urgency": round(base_urgency, 1),
            "storage_multiplier": storage_mult,
            "category_multiplier": category_mult,
            "storage_type": storage_type,
            "food_category": food_category,
        }
    }


def compute_urgency_category_legacy(expiry_time: Union[datetime, str], storage_type: str) -> str:
    """
    Legacy function for backward compatibility.
    Returns just the category label.
    """
    result = compute_urgency_score(expiry_time, storage_type)
    return result["category"]