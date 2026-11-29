"""Category Matching Engine - Match food categories with recipient requirements."""
from typing import Dict, List, Set, Optional
from dataclasses import dataclass

# Food category hierarchy and compatibility
# Categories: Prepared, Produce, Bakery, Dairy, Other

# Category compatibility matrix: how well a donation category matches a recipient need
# 1.0 = perfect match, 0.5 = acceptable, 0.0 = incompatible
CATEGORY_COMPATIBILITY = {
    "Prepared": {
        "Prepared": 1.0,
        "Produce": 0.3,      # Can supplement meals
        "Bakery": 0.4,       # Can supplement meals
        "Dairy": 0.5,        # Can supplement meals
        "Other": 0.3,
    },
    "Produce": {
        "Prepared": 0.2,
        "Produce": 1.0,
        "Bakery": 0.1,
        "Dairy": 0.1,
        "Other": 0.2,
    },
    "Bakery": {
        "Prepared": 0.3,
        "Produce": 0.1,
        "Bakery": 1.0,
        "Dairy": 0.2,
        "Other": 0.2,
    },
    "Dairy": {
        "Prepared": 0.3,
        "Produce": 0.1,
        "Bakery": 0.2,
        "Dairy": 1.0,
        "Other": 0.2,
    },
    "Other": {
        "Prepared": 0.3,
        "Produce": 0.2,
        "Bakery": 0.2,
        "Dairy": 0.2,
        "Other": 0.8,
    },
}

# Nutritional profile by category (for balanced diet matching)
CATEGORY_NUTRITION = {
    "Prepared": {"protein": 0.7, "carbs": 0.8, "vitamins": 0.4, "calories": 0.9},
    "Produce": {"protein": 0.2, "carbs": 0.5, "vitamins": 1.0, "calories": 0.3},
    "Bakery": {"protein": 0.3, "carbs": 1.0, "vitamins": 0.1, "calories": 0.8},
    "Dairy": {"protein": 0.9, "carbs": 0.4, "vitamins": 0.5, "calories": 0.7},
    "Other": {"protein": 0.4, "carbs": 0.5, "vitamins": 0.4, "calories": 0.5},
}

# Storage compatibility: recipient storage capability vs donation storage requirement
# Recipient capability (key) -> what they can accept (value)
# Frozen capability can handle all; Refrigerated can handle Refrigerated + Room Temp; Room Temp only Room Temp
STORAGE_COMPATIBILITY = {
    "Frozen": {"Frozen": 1.0, "Refrigerated": 1.0, "Room Temp": 1.0},
    "Refrigerated": {"Frozen": 0.0, "Refrigerated": 1.0, "Room Temp": 1.0},
    "Room Temp": {"Frozen": 0.0, "Refrigerated": 0.0, "Room Temp": 1.0},
}


@dataclass
class CategoryMatchResult:
    """Result of category matching between donation and recipient."""
    compatibility_score: float  # 0.0 - 1.0
    matched_categories: List[str]
    missing_categories: List[str]
    nutritional_balance: Dict[str, float]
    storage_compatible: bool
    notes: List[str]


def get_recipient_category_preferences(recipient: Dict) -> Dict[str, float]:
    """
    Extract recipient's category preferences from their profile.
    Returns dict of category -> weight (0.0-1.0)
    """
    # Check for explicit preferences in user profile
    prefs = recipient.get("category_preferences", {})
    if prefs:
        # Normalize to 0-1 scale
        max_val = max(prefs.values()) if prefs else 1.0
        return {k: v / max_val for k, v in prefs.items()}

    # Default: equal preference for all categories
    return {
        "Prepared": 1.0,
        "Produce": 1.0,
        "Bakery": 1.0,
        "Dairy": 1.0,
        "Other": 0.5,
    }


def get_recipient_storage_capability(recipient: Dict) -> str:
    """Get recipient's storage capability (highest level they can handle)."""
    # Check for explicit storage capability
    capability = recipient.get("storage_capability", "Room Temp")
    if capability not in ["Frozen", "Refrigerated", "Room Temp"]:
        return "Room Temp"
    return capability


def compute_category_match(
    donation_category: str,
    donation_storage: str,
    recipient: Dict,
    current_inventory: Optional[List[Dict]] = None
) -> CategoryMatchResult:
    """
    Compute how well a donation matches a recipient's category needs.

    Args:
        donation_category: Category of the donation (Prepared, Produce, Bakery, Dairy, Other)
        donation_storage: Storage type required (Frozen, Refrigerated, Room Temp)
        recipient: Recipient user profile dict
        current_inventory: List of recipient's current claimed donations (for nutritional balance)

    Returns:
        CategoryMatchResult with compatibility score and details
    """
    prefs = get_recipient_category_preferences(recipient)
    storage_capability = get_recipient_storage_capability(recipient)

    notes = []

    # 1. Category compatibility (direct match)
    compat_matrix = CATEGORY_COMPATIBILITY.get(donation_category, {})
    direct_compat = compat_matrix.get(donation_category, 0.0)

    # 2. Preference weight
    pref_weight = prefs.get(donation_category, 0.5)

    # 3. Storage compatibility
    storage_compat = STORAGE_COMPATIBILITY.get(storage_capability, {}).get(donation_storage, 0.0)
    storage_compatible = storage_compat > 0.0

    if not storage_compatible:
        notes.append(f"⚠️ Recipient cannot store {donation_storage} items (capability: {storage_capability})")

    # 4. Nutritional balance (if inventory provided)
    nutritional_balance = {}
    if current_inventory:
        # Calculate current nutritional profile
        current_nutrition = {"protein": 0, "carbs": 0, "vitamins": 0, "calories": 0}
        total_kg = 0

        for item in current_inventory:
            cat = item.get("food_category", "Other")
            kg = item.get("quantity_kg", 0)
            nut = CATEGORY_NUTRITION.get(cat, CATEGORY_NUTRITION["Other"])
            for k in current_nutrition:
                current_nutrition[k] += nut[k] * kg
            total_kg += kg

        if total_kg > 0:
            for k in current_nutrition:
                current_nutrition[k] /= total_kg

        # Donation nutrition
        donation_nut = CATEGORY_NUTRITION.get(donation_category, CATEGORY_NUTRITION["Other"])

        # Calculate balance improvement (what nutrients are lacking)
        # Ideal balanced diet: protein=0.5, carbs=0.5, vitamins=0.5, calories=0.6
        ideal = {"protein": 0.5, "carbs": 0.5, "vitamins": 0.5, "calories": 0.6}

        balance_score = 0.0
        for nutrient, ideal_val in ideal.items():
            current = current_nutrition.get(nutrient, 0)
            donation_val = donation_nut.get(nutrient, 0)
            # If current is below ideal, donation helps
            if current < ideal_val:
                improvement = min(donation_val, ideal_val - current)
                balance_score += improvement / ideal_val

        nutritional_balance = {
            "current": current_nutrition,
            "donation": donation_nut,
            "ideal": ideal,
            "balance_score": min(balance_score / len(ideal), 1.0)
        }

    # Combined compatibility score
    # Weights: direct match 40%, preference 30%, storage 20%, nutrition 10%
    if current_inventory:
        score = (
            direct_compat * 0.35 +
            pref_weight * 0.25 +
            (storage_compat if storage_compatible else 0.0) * 0.20 +
            nutritional_balance.get("balance_score", 0) * 0.20
        )
    else:
        score = (
            direct_compat * 0.45 +
            pref_weight * 0.35 +
            (storage_compat if storage_compatible else 0.0) * 0.20
        )

    # Determine matched/missing categories based on preferences
    matched = [cat for cat, w in prefs.items() if w >= 0.7 and cat == donation_category]
    missing = [cat for cat, w in prefs.items() if w >= 0.7 and cat != donation_category]

    if score > 0.7:
        notes.append(f"✅ Excellent category match for {donation_category}")
    elif score > 0.4:
        notes.append(f"📋 Good category match for {donation_category}")
    else:
        notes.append(f"⚠️ Limited category match for {donation_category}")

    return CategoryMatchResult(
        compatibility_score=round(score, 3),
        matched_categories=matched,
        missing_categories=missing,
        nutritional_balance=nutritional_balance,
        storage_compatible=storage_compatible,
        notes=notes
    )


def get_category_recommendations(
    recipient: Dict,
    available_donations: List[Dict],
    top_n: int = 5
) -> List[Dict]:
    """
    Get top category-matched donations for a recipient.
    Returns sorted list with category match details.
    """
    # Get recipient's current inventory (claimed but not delivered)
    # In production, fetch from claims table
    current_inventory = []  # Placeholder

    results = []
    for donation in available_donations:
        match = compute_category_match(
            donation.get("food_category", "Other"),
            donation.get("storage_type", "Room Temp"),
            recipient,
            current_inventory
        )

        results.append({
            "donation_id": donation.get("id"),
            "food_name": donation.get("food_name"),
            "food_category": donation.get("food_category"),
            "quantity_kg": donation.get("quantity_kg"),
            "storage_type": donation.get("storage_type"),
            "category_match_score": match.compatibility_score,
            "storage_compatible": match.storage_compatible,
            "nutritional_balance": match.nutritional_balance,
            "match_notes": match.notes,
        })

    # Sort by category match score descending
    results.sort(key=lambda x: x["category_match_score"], reverse=True)
    return results[:top_n]


def get_recipient_nutritional_gaps(recipient: Dict, current_inventory: List[Dict]) -> Dict[str, float]:
    """
    Identify which nutritional categories the recipient is lacking.
    Returns dict of category -> gap score (higher = more needed).
    """
    if not current_inventory:
        # No inventory - all categories equally needed
        return {cat: 1.0 for cat in CATEGORY_NUTRITION.keys()}

    # Calculate current nutritional profile
    current_nutrition = {"protein": 0, "carbs": 0, "vitamins": 0, "calories": 0}
    total_kg = 0

    for item in current_inventory:
        cat = item.get("food_category", "Other")
        kg = item.get("quantity_kg", 0)
        nut = CATEGORY_NUTRITION.get(cat, CATEGORY_NUTRITION["Other"])
        for k in current_nutrition:
            current_nutrition[k] += nut[k] * kg
        total_kg += kg

    if total_kg == 0:
        return {cat: 1.0 for cat in CATEGORY_NUTRITION.keys()}

    for k in current_nutrition:
        current_nutrition[k] /= total_kg

    # Ideal balanced diet
    ideal = {"protein": 0.5, "carbs": 0.5, "vitamins": 0.5, "calories": 0.6}

    # Find which food categories would best fill gaps
    gaps = {}
    for cat, nut in CATEGORY_NUTRITION.items():
        gap_score = 0.0
        for nutrient, ideal_val in ideal.items():
            current = current_nutrition.get(nutrient, 0)
            donation_val = nut.get(nutrient, 0)
            if current < ideal_val:
                gap_score += min(donation_val, ideal_val - current) / ideal_val
        gaps[cat] = gap_score / len(ideal)

    return gaps