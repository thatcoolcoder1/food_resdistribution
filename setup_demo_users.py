#!/usr/bin/env python
"""Setup demo users with passwords for testing."""
import sys
sys.path.insert(0, '.')

import backend.services as services
from backend.models import User

# Force in-memory store
services._is_db_configured = lambda: False
services._in_memory_users.clear()

# Password hashing
import hashlib
import secrets

def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    return hashlib.sha256((password + salt).encode()).hexdigest() + ":" + salt

# Create demo users
demo_users = [
    User(
        name="Test Donor Inc.",
        role="DONOR",
        address="Alpha 1, Greater Noida, Uttar Pradesh",
        latitude=28.4764,
        longitude=77.5140,
        contact_email="donor@test.com",
        password_hash=hash_password("donor123")
    ),
    User(
        name="Hope Food Bank",
        role="RECIPIENT",
        address="Knowledge Park III, Greater Noida, Uttar Pradesh",
        latitude=28.449951728008557,
        longitude=77.5249831781375,
        contact_email="recipient@test.com",
        password_hash=hash_password("recipient123"),
        subscription_status="paid",
    ),
    User(
        name="Food Rescue Malaysia Updated",
        role="RECIPIENT",
        address="789 Charity Road, Petaling Jaya",
        latitude=3.10,
        longitude=101.64,
        contact_email="foodrescue@test.com",
        password_hash=hash_password("recipient123"),
        subscription_status="paid",
    ),
    User(
        name="Logistics Team Alpha",
        role="LOGISTICS",
        address="321 Logistics Hub, Shah Alam",
        latitude=3.07,
        longitude=101.54,
        contact_email="logistics@test.com",
        password_hash=hash_password("admin123")
    ),
    User(
        name="System Administrator",
        role="ADMIN",
        address="Admin Office, Putrajaya",
        latitude=2.92,
        longitude=101.69,
        contact_email="admin@test.com",
        password_hash=hash_password("admin123")
    ),
]

print("Creating demo users...")
for user in demo_users:
    created = services.create_user(user)
    print(f"  Created: {created['name']} ({created['role']}) - {created['contact_email']} - Subscription: {created.get('subscription_status', 'unsubscribed')}")

print("\nDemo users created successfully!")
print("\nLogin credentials:")
print("  Donor:       donor@test.com       / donor123")
print("  Recipient:   recipient@test.com   / recipient123 (SUBSCRIBED)")
print("  Recipient2:  foodrescue@test.com  / recipient123 (SUBSCRIBED)")
print("  Logistics:   logistics@test.com    / admin123")
print("  Admin:       admin@test.com       / admin123")