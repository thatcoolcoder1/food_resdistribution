"""AI-2.7 algorithm test harness - forced in-memory so results are deterministic."""
import uuid
from datetime import datetime, timedelta

import backend.services as services

# Force in-memory store (project Supabase is live; we want a clean sandbox)
services._is_db_configured = lambda: False
services._in_memory_users.clear()
services._in_memory_donations.clear()
services._in_memory_claims.clear()

from backend.models import User, Donation
from engine.matching import get_ranked_matches_for_recipient, get_logistics_matching_report

now = datetime.now()

donor_id = str(uuid.uuid4())
services.create_user(User(id=donor_id, name="Test Donor", role="DONOR", address="Donor HQ",
                          latitude=3.14, longitude=101.70))

recipient_specs = [
    ("Room Temp Recipient", "Room Temp", "ACTIVE"),
    ("Refrigerated Recipient", "Refrigerated", "ACTIVE"),
    ("Frozen Recipient", "Frozen", "ACTIVE"),
    ("Suspended Recipient", "Room Temp", "SUSPENDED"),
]
recipient_ids = {}
for name, cap, status in recipient_specs:
    u = User(id=str(uuid.uuid4()), name=name, role="RECIPIENT", address=name,
             latitude=3.14, longitude=101.69)
    stored = services.create_user(u)
    # Attach fields the User model does not define (storage/status live only in JSON profiles)
    record = next(r for r in services._in_memory_users if r["id"] == stored["id"])
    record["storage_capability"] = cap
    record["status"] = status
    recipient_ids[name] = stored["id"]

donations = [
    ("Fresh Bread", "Bakery", 10.0, 24, "Room Temp"),
    ("Fresh Milk", "Dairy", 20.0, 6, "Refrigerated"),
    ("Frozen Veg", "Produce", 15.0, 48, "Frozen"),
    ("Extra Items", "Other", 10.0, 24, "Room Temp"),
]
donation_ids = {}
for name, cat, qty, hrs, storage in donations:
    d = Donation(id=str(uuid.uuid4()), donor_id=donor_id, donor_name="Test Donor",
                 food_name=name, food_category=cat, quantity_kg=qty,
                 expiry_time=now + timedelta(hours=hrs), storage_type=storage,
                 latitude=3.14, longitude=101.70)
    stored = services.create_donation(d)
    donation_ids[name] = stored["id"]

# Expired + zero-qty listings inserted directly (Pydantic rejects both)
services._in_memory_donations.append({
    "id": "expired_id", "food_name": "Expired Bread", "food_category": "Bakery",
    "quantity_kg": 5.0, "expiry_time": (now - timedelta(hours=1)).isoformat(),
    "storage_type": "Room Temp", "latitude": 3.14, "longitude": 101.70, "status": "AVAILABLE",
})
services._in_memory_donations.append({
    "id": "zero_qty_id", "food_name": "Zero Qty", "food_category": "Prepared",
    "quantity_kg": 0.0, "expiry_time": (now + timedelta(hours=24)).isoformat(),
    "storage_type": "Room Temp", "latitude": 3.14, "longitude": 101.70, "status": "AVAILABLE",
})

failures = []


def check(label, condition, detail=""):
    status = "PASS" if condition else "FAIL"
    print(f"  [{status}] {label}{' | ' + detail if detail else ''}")
    if not condition:
        failures.append(label)


def show_matches(rid):
    matches = get_ranked_matches_for_recipient(rid)
    for m in matches:
        print("    {} | cat={} storage={} score={:.3f} urgency={} storage_ok={}".format(
            m["donation"]["food_name"], m["donation"]["food_category"],
            m["donation"]["storage_type"], m["match_score"],
            m["urgency_level"], m["storage_compatible"]))
    return matches


print("=== AI-2.7 Algorithm Testing (in-memory sandbox) ===")
print()

print("--- Test 1: Room Temp recipient (Room Temp storage only) ---")
m = show_matches(recipient_ids["Room Temp Recipient"])
names = {x["donation"]["food_name"] for x in m}
check("Room Temp recipient sees Room Temp items", {"Fresh Bread", "Extra Items"} <= names, str(names))
check("Room Temp recipient blocked from Refrigerated", "Fresh Milk" not in names)
check("Room Temp recipient blocked from Frozen", "Frozen Veg" not in names)

print()
print("--- Test 2: Refrigerated recipient (Refrigerated + Room Temp) ---")
m = show_matches(recipient_ids["Refrigerated Recipient"])
names = {x["donation"]["food_name"] for x in m}
check("Refrigerated recipient gets Refrigerated items", "Fresh Milk" in names, str(names))
check("Refrigerated recipient gets Room Temp items", {"Fresh Bread", "Extra Items"} <= names)
check("Refrigerated recipient blocked from Frozen", "Frozen Veg" not in names)

print()
print("--- Test 3: Frozen recipient (everything) ---")
m = show_matches(recipient_ids["Frozen Recipient"])
names = {x["donation"]["food_name"] for x in m}
check("Frozen recipient gets all four storage types",
      {"Fresh Bread", "Fresh Milk", "Frozen Veg", "Extra Items"} <= names, str(names))
check("Frozen recipient match scores sorted desc",
      all(m[i]["match_score"] >= m[i + 1]["match_score"] for i in range(len(m) - 1)))

print()
print("--- Test 4: Suspended recipient (0 matches expected) ---")
m = get_ranked_matches_for_recipient(recipient_ids["Suspended Recipient"])
check("Suspended recipient gets no matches", len(m) == 0, f"got {len(m)}")

print()
print("--- Test 5: Invalid recipient ID (0 matches expected) ---")
m = get_ranked_matches_for_recipient("nonexistent")
check("Invalid recipient id gets no matches", len(m) == 0, f"got {len(m)}")

print()
print("--- Test 6: Expired + zero-qty listings filtered ---")
m = get_ranked_matches_for_recipient(recipient_ids["Frozen Recipient"])
ids = {x["donation"]["id"] for x in m}
check("Expired listing filtered", "expired_id" not in ids)
check("Zero-qty listing filtered", "zero_qty_id" not in ids)

print()
print("--- Test 7: Storage-incompatible listings never score above compatible ones ---")
m = get_ranked_matches_for_recipient(recipient_ids["Room Temp Recipient"])
check("All returned matches are storage compatible",
      all(x["storage_compatible"] for x in m))

print()
print("--- Test 8: Logistics matching report structure ---")
report = get_logistics_matching_report(recipient_ids["Frozen Recipient"], top_n=10)
check("Report non-empty", len(report) > 0, f"{len(report)} entries")
required = ["donation_id", "food_name", "quantity_kg", "food_category", "storage_type",
            "urgency_level", "urgency_score", "hours_remaining", "distance_km",
            "match_score", "recipient_name", "recipient_id", "donor_name",
            "pickup_address", "pickup_lat", "pickup_lon", "delivery_lat", "delivery_lon",
            "category_match_score", "storage_compatible", "notes", "recommended_action"]
for r in report:
    missing = [f for f in required if not hasattr(r, f)]
    check(f"Report entry '{r.food_name}' has all fields", not missing, str(missing))
    check(f"Report action '{r.recommended_action}' valid for {r.hours_remaining:.0f}h",
          r.recommended_action in {"IMMEDIATE", "TODAY", "THIS_WEEK", "ASAP"})
    print("    {} | {} | {:.0%} | {}h | action={}".format(
        r.food_name, r.food_category, r.match_score, r.hours_remaining, r.recommended_action))

print()
print("--- Test 9: Report for expired/invalid recipient ---")
check("Invalid id -> empty report", get_logistics_matching_report("nonexistent") == [])

print()
if failures:
    print(f"=== {len(failures)} FAILURE(S) ===")
    for f in failures:
        print("  -", f)
    raise SystemExit(1)
print("=== ALL AI-2.7 CHECKS PASSED ===")