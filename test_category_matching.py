"""Test script for the category matching engine."""
from engine.category_matching import (
    compute_category_match,
    get_category_recommendations,
    get_recipient_nutritional_gaps,
    get_recipient_category_preferences,
    get_recipient_storage_capability,
    CATEGORY_COMPATIBILITY,
    CATEGORY_NUTRITION,
    STORAGE_COMPATIBILITY
)


def test_compatibility_matrix():
    """Test category compatibility matrix."""
    assert CATEGORY_COMPATIBILITY["Prepared"]["Prepared"] == 1.0
    assert CATEGORY_COMPATIBILITY["Produce"]["Produce"] == 1.0
    assert CATEGORY_COMPATIBILITY["Prepared"]["Produce"] == 0.3
    assert CATEGORY_COMPATIBILITY["Dairy"]["Bakery"] == 0.2
    print("[PASS] Compatibility matrix correct")


def test_storage_compatibility():
    """Test storage compatibility matrix."""
    # Frozen capability can handle all
    assert STORAGE_COMPATIBILITY["Frozen"]["Frozen"] == 1.0
    assert STORAGE_COMPATIBILITY["Frozen"]["Refrigerated"] == 1.0
    assert STORAGE_COMPATIBILITY["Frozen"]["Room Temp"] == 1.0
    # Refrigerated capability can handle Refrigerated + Room Temp
    assert STORAGE_COMPATIBILITY["Refrigerated"]["Frozen"] == 0.0
    assert STORAGE_COMPATIBILITY["Refrigerated"]["Refrigerated"] == 1.0
    assert STORAGE_COMPATIBILITY["Refrigerated"]["Room Temp"] == 1.0
    # Room Temp capability can only handle Room Temp
    assert STORAGE_COMPATIBILITY["Room Temp"]["Frozen"] == 0.0
    assert STORAGE_COMPATIBILITY["Room Temp"]["Refrigerated"] == 0.0
    assert STORAGE_COMPATIBILITY["Room Temp"]["Room Temp"] == 1.0
    print("[PASS] Storage compatibility correct")


def test_nutrition_profiles():
    """Test nutritional profiles by category."""
    assert CATEGORY_NUTRITION["Prepared"]["protein"] == 0.7
    assert CATEGORY_NUTRITION["Produce"]["vitamins"] == 1.0
    assert CATEGORY_NUTRITION["Bakery"]["carbs"] == 1.0
    assert CATEGORY_NUTRITION["Dairy"]["protein"] == 0.9
    print("[PASS] Nutrition profiles correct")


def test_recipient_preferences_default():
    """Test default recipient preferences."""
    recipient = {}
    prefs = get_recipient_category_preferences(recipient)
    assert prefs["Prepared"] == 1.0
    assert prefs["Produce"] == 1.0
    assert prefs["Other"] == 0.5
    print("[PASS] Default preferences correct")


def test_recipient_preferences_custom():
    """Test custom recipient preferences."""
    recipient = {"category_preferences": {"Prepared": 10, "Produce": 5, "Dairy": 3}}
    prefs = get_recipient_category_preferences(recipient)
    assert prefs["Prepared"] == 1.0
    assert prefs["Produce"] == 0.5
    assert prefs["Dairy"] == 0.3
    print("[PASS] Custom preferences correct")


def test_storage_capability():
    """Test storage capability extraction."""
    assert get_recipient_storage_capability({}) == "Room Temp"
    assert get_recipient_storage_capability({"storage_capability": "Frozen"}) == "Frozen"
    assert get_recipient_storage_capability({"storage_capability": "Invalid"}) == "Room Temp"
    print("[PASS] Storage capability correct")


def test_perfect_category_match():
    """Test perfect category match with compatible storage."""
    recipient = {
        "category_preferences": {"Prepared": 10, "Produce": 5},
        "storage_capability": "Refrigerated"
    }

    result = compute_category_match("Prepared", "Refrigerated", recipient)

    assert result.compatibility_score > 0.7
    assert result.storage_compatible is True
    assert "Excellent" in result.notes[0]
    print(f"[PASS] Perfect match: score={result.compatibility_score}")


def test_storage_incompatible():
    """Test storage incompatibility reduces score."""
    recipient = {
        "category_preferences": {"Prepared": 10},
        "storage_capability": "Room Temp"
    }

    result = compute_category_match("Prepared", "Frozen", recipient)

    assert result.storage_compatible is False
    # Score calculation: direct_compat=1.0*0.45 + pref=1.0*0.35 + storage=0.0*0.20 = 0.8
    # Storage incompatibility only zeros the storage component, not the whole score
    assert result.compatibility_score == 0.8
    assert any("⚠️" in note for note in result.notes)
    print(f"[PASS] Storage incompatible: score={result.compatibility_score}")


def test_nutritional_balance():
    """Test nutritional balance calculation."""
    recipient = {"category_preferences": {"Prepared": 5, "Produce": 5}}

    # Current inventory: only bakery (high carbs, low protein/vitamins)
    inventory = [
        {"food_category": "Bakery", "quantity_kg": 50},
        {"food_category": "Bakery", "quantity_kg": 30},
    ]

    # Donation: Produce (high vitamins) - should improve balance
    result = compute_category_match("Produce", "Room Temp", recipient, inventory)

    assert "nutritional_balance" in result.__dict__
    assert "balance_score" in result.nutritional_balance
    assert result.nutritional_balance["balance_score"] > 0
    print(f"[PASS] Nutritional balance: score={result.nutritional_balance['balance_score']}")


def test_category_recommendations():
    """Test getting category-based recommendations."""
    recipient = {
        "category_preferences": {"Prepared": 10, "Produce": 5, "Dairy": 3},
        "storage_capability": "Refrigerated"
    }

    donations = [
        {"id": "1", "food_name": "Prepared Meals", "food_category": "Prepared", "quantity_kg": 20, "storage_type": "Refrigerated"},
        {"id": "2", "food_name": "Fresh Apples", "food_category": "Produce", "quantity_kg": 15, "storage_type": "Room Temp"},
        {"id": "3", "food_name": "Milk", "food_category": "Dairy", "quantity_kg": 10, "storage_type": "Refrigerated"},
        {"id": "4", "food_name": "Bread", "food_category": "Bakery", "quantity_kg": 25, "storage_type": "Room Temp"},
    ]

    results = get_category_recommendations(recipient, donations, top_n=3)

    assert len(results) == 3
    # Prepared should rank highest (preference 1.0 + compatible storage)
    assert results[0]["food_category"] == "Prepared"
    # Produce ranks second (preference 0.5 + compatible storage + better cross-category compatibility)
    assert results[1]["food_category"] == "Produce"
    print(f"[PASS] Recommendations: {[r['food_category'] for r in results]}")


def test_nutritional_gaps():
    """Test identifying nutritional gaps."""
    # No inventory - all gaps equal
    gaps = get_recipient_nutritional_gaps({}, [])
    assert all(v == 1.0 for v in gaps.values())
    print("[PASS] Empty inventory gaps correct")

    # Inventory with only bakery - should need protein/vitamins
    inventory = [
        {"food_category": "Bakery", "quantity_kg": 100},
    ]
    gaps = get_recipient_nutritional_gaps({}, inventory)
    # Produce and Dairy should have higher gaps (provide vitamins/protein)
    assert gaps["Produce"] > gaps["Bakery"]
    assert gaps["Dairy"] > gaps["Bakery"]
    print(f"[PASS] Nutritional gaps: {gaps}")


def run_all_tests():
    """Run all tests."""
    print("Running category matching tests...\n")

    test_compatibility_matrix()
    test_storage_compatibility()
    test_nutrition_profiles()
    test_recipient_preferences_default()
    test_recipient_preferences_custom()
    test_storage_capability()
    test_perfect_category_match()
    test_storage_incompatible()
    test_nutritional_balance()
    test_category_recommendations()
    test_nutritional_gaps()

    print("\n[SUCCESS] All tests passed!")


if __name__ == "__main__":
    run_all_tests()