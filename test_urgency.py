"""Test script for the enhanced urgency scoring system."""
from datetime import datetime, timedelta
from engine.urgency import (
    compute_urgency_score,
    compute_hours_until_expiry,
    get_urgency_category,
    STORAGE_URGENCY_MULTIPLIER,
    CATEGORY_BASE_URGENCY,
    URGENCY_THRESHOLDS
)


def test_hours_until_expiry():
    """Test hours until expiry calculation."""
    now = datetime.now()
    future = now + timedelta(hours=5)
    past = now - timedelta(hours=2)

    # Allow small floating point differences
    assert abs(compute_hours_until_expiry(future) - 5.0) < 0.01
    assert compute_hours_until_expiry(past) == 0.0  # Should not be negative
    print("[PASS] compute_hours_until_expiry tests passed")


def test_urgency_categories():
    """Test urgency category thresholds."""
    assert get_urgency_category(1.0) == "CRITICAL"
    assert get_urgency_category(3.0) == "HIGH"
    assert get_urgency_category(8.0) == "MEDIUM"
    assert get_urgency_category(18.0) == "LOW"
    assert get_urgency_category(30.0) == "NORMAL"
    print("[PASS] get_urgency_category tests passed")


def test_storage_multipliers():
    """Test storage type multipliers."""
    assert STORAGE_URGENCY_MULTIPLIER["Frozen"] == 0.3
    assert STORAGE_URGENCY_MULTIPLIER["Refrigerated"] == 0.6
    assert STORAGE_URGENCY_MULTIPLIER["Room Temp"] == 1.0
    print("[PASS] Storage multipliers correct")


def test_category_multipliers():
    """Test food category multipliers."""
    assert CATEGORY_BASE_URGENCY["Prepared"] == 1.2
    assert CATEGORY_BASE_URGENCY["Dairy"] == 1.1
    assert CATEGORY_BASE_URGENCY["Produce"] == 1.0
    assert CATEGORY_BASE_URGENCY["Bakery"] == 0.9
    assert CATEGORY_BASE_URGENCY["Other"] == 1.0
    print("[PASS] Category multipliers correct")


def test_critical_expiry():
    """Test critical expiry (less than 2 hours)."""
    now = datetime.now()
    expiry = now + timedelta(hours=1)

    result = compute_urgency_score(expiry, "Room Temp", "Prepared")
    assert result["category"] == "CRITICAL"
    assert result["score"] > 80  # Should be very high
    print(f"[PASS] Critical expiry: {result['category']} - Score: {result['score']}")


def test_high_urgency():
    """Test high urgency (2-6 hours)."""
    now = datetime.now()
    expiry = now + timedelta(hours=4)

    result = compute_urgency_score(expiry, "Room Temp", "Produce")
    assert result["category"] == "HIGH"
    print(f"[PASS] High urgency: {result['category']} - Score: {result['score']}")


def test_storage_type_effect():
    """Test that storage type affects urgency score."""
    now = datetime.now()
    expiry = now + timedelta(hours=4)  # HIGH category

    room_temp = compute_urgency_score(expiry, "Room Temp", "Produce")
    refrigerated = compute_urgency_score(expiry, "Refrigerated", "Produce")
    frozen = compute_urgency_score(expiry, "Frozen", "Produce")

    # Frozen should have lowest urgency score
    assert frozen["score"] < refrigerated["score"] < room_temp["score"]
    print(f"[PASS] Storage effect: Room Temp={room_temp['score']}, Refrigerated={refrigerated['score']}, Frozen={frozen['score']}")


def test_category_effect():
    """Test that food category affects urgency score."""
    now = datetime.now()
    expiry = now + timedelta(hours=4)  # HIGH category

    prepared = compute_urgency_score(expiry, "Room Temp", "Prepared")
    dairy = compute_urgency_score(expiry, "Room Temp", "Dairy")
    produce = compute_urgency_score(expiry, "Room Temp", "Produce")
    bakery = compute_urgency_score(expiry, "Room Temp", "Bakery")

    # Prepared should have highest urgency
    assert prepared["score"] > dairy["score"] > produce["score"] > bakery["score"]
    print(f"[PASS] Category effect: Prepared={prepared['score']}, Dairy={dairy['score']}, Produce={produce['score']}, Bakery={bakery['score']}")


def test_expired_food():
    """Test expired food (negative hours remaining)."""
    now = datetime.now()
    expiry = now - timedelta(hours=1)

    result = compute_urgency_score(expiry, "Room Temp", "Produce")
    assert result["hours_remaining"] == 0.0
    assert result["category"] == "CRITICAL"
    assert result["score"] == 100.0
    print(f"[PASS] Expired food: {result['category']} - Score: {result['score']}")


def test_normal_food():
    """Test food with plenty of time (24+ hours)."""
    now = datetime.now()
    expiry = now + timedelta(hours=48)

    result = compute_urgency_score(expiry, "Room Temp", "Produce")
    assert result["category"] == "NORMAL"
    assert result["score"] < 15  # Should be low
    print(f"[PASS] Normal food: {result['category']} - Score: {result['score']}")


def test_return_structure():
    """Test that return structure has all required fields."""
    now = datetime.now()
    expiry = now + timedelta(hours=5)

    result = compute_urgency_score(expiry, "Refrigerated", "Dairy")

    required_keys = ["score", "category", "hours_remaining", "factors"]
    for key in required_keys:
        assert key in result, f"Missing key: {key}"

    factor_keys = ["base_urgency", "storage_multiplier", "category_multiplier", "storage_type", "food_category"]
    for key in factor_keys:
        assert key in result["factors"], f"Missing factor key: {key}"

    assert result["factors"]["storage_type"] == "Refrigerated"
    assert result["factors"]["food_category"] == "Dairy"
    print("[PASS] Return structure correct")


def run_all_tests():
    """Run all tests."""
    print("Running urgency scoring tests...\n")

    test_hours_until_expiry()
    test_urgency_categories()
    test_storage_multipliers()
    test_category_multipliers()
    test_critical_expiry()
    test_high_urgency()
    test_storage_type_effect()
    test_category_effect()
    test_expired_food()
    test_normal_food()
    test_return_structure()

    print("\n[SUCCESS] All tests passed!")


if __name__ == "__main__":
    run_all_tests()