from datetime import datetime, timedelta
from backend.services import create_donation, create_user, get_all_donations, get_all_users
from backend.models import Donation, User
from config import DEFAULT_CITY_LAT, DEFAULT_CITY_LON

def seed_database():
    """Seeds the database/store with 5-10 realistic sample users and donations near default coords if not present."""

    # Check if users already exist
    existing_users = get_all_users()
    if not existing_users:
        users = [
            User(
                id="usr_donor_1",
                name="Greater Noida Bakery & Cafe",
                role="DONOR",
                address="Alpha 1, Greater Noida, Uttar Pradesh",
                latitude=DEFAULT_CITY_LAT + 0.002,
                longitude=DEFAULT_CITY_LON + 0.010,
                contact_email="contact@gnbakery.in"
            ),
            User(
                id="usr_recipient_1",
                name="Greater Noida Community Food Bank",
                role="RECIPIENT",
                address="Knowledge Park III, Greater Noida, Uttar Pradesh",
                latitude=DEFAULT_CITY_LAT + 0.004,
                longitude=DEFAULT_CITY_LON - 0.009,
                contact_email="help@gnfoodbank.org"
            ),
            User(
                id="usr_logistics_1",
                name="Noida Express Logistics",
                role="LOGISTICS",
                address="Sector Delta 1, Greater Noida, Uttar Pradesh",
                latitude=DEFAULT_CITY_LAT - 0.006,
                longitude=DEFAULT_CITY_LON + 0.006,
                contact_email="dispatch@noidaexpress.in"
            )
        ]
        for u in users:
            create_user(u)
        print(f"Seeded {len(users)} default users.")
    else:
        print("Users already present, skipping user seed.")

    # Check if donations already exist
    existing_donations = get_all_donations()
    if len(existing_donations) < 5:
        now = datetime.now()
        donations = [
            Donation(
                donor_id="usr_donor_1",
                donor_name="Greater Noida Bakery & Cafe",
                food_name="Fresh Sourdough Bread & Buns",
                food_category="Bakery",
                quantity_kg=12.0,
                expiry_time=now + timedelta(hours=3),
                storage_type="Room Temp",
                latitude=DEFAULT_CITY_LAT + 0.002,
                longitude=DEFAULT_CITY_LON + 0.010,
                status="AVAILABLE"
            ),
            Donation(
                donor_id="usr_donor_1",
                donor_name="Alpha Commercial Kitchen",
                food_name="Packed Veg Biryani Boxes",
                food_category="Prepared",
                quantity_kg=25.0,
                expiry_time=now + timedelta(hours=5),
                storage_type="Refrigerated",
                latitude=DEFAULT_CITY_LAT + 0.003,
                longitude=DEFAULT_CITY_LON + 0.011,
                status="AVAILABLE"
            ),
            Donation(
                donor_id="usr_donor_1",
                donor_name="Pari Chowk Organic Hub",
                food_name="Assorted Organic Vegetables",
                food_category="Produce",
                quantity_kg=35.0,
                expiry_time=now + timedelta(hours=22),
                storage_type="Room Temp",
                latitude=DEFAULT_CITY_LAT - 0.014,
                longitude=DEFAULT_CITY_LON + 0.006,
                status="AVAILABLE"
            ),
            Donation(
                donor_id="usr_donor_1",
                donor_name="Gamma 1 Daily Mart",
                food_name="Fresh Milk Packets & Curd",
                food_category="Dairy",
                quantity_kg=18.0,
                expiry_time=now + timedelta(hours=12),
                storage_type="Refrigerated",
                latitude=DEFAULT_CITY_LAT + 0.006,
                longitude=DEFAULT_CITY_LON + 0.001,
                status="AVAILABLE"
            ),
            Donation(
                donor_id="usr_donor_1",
                donor_name="Knowledge Park Campus Canteen",
                food_name="Sandwiches & Salad Boxes",
                food_category="Prepared",
                quantity_kg=15.0,
                expiry_time=now + timedelta(hours=4),
                storage_type="Refrigerated",
                latitude=DEFAULT_CITY_LAT + 0.004,
                longitude=DEFAULT_CITY_LON - 0.009,
                status="AVAILABLE"
            ),
            Donation(
                donor_id="usr_donor_1",
                donor_name="Delta 2 Fresh Fruits Stall",
                food_name="Seasonal Apples & Bananas",
                food_category="Produce",
                quantity_kg=28.0,
                expiry_time=now + timedelta(hours=30),
                storage_type="Room Temp",
                latitude=DEFAULT_CITY_LAT - 0.008,
                longitude=DEFAULT_CITY_LON + 0.004,
                status="AVAILABLE"
            ),
            Donation(
                donor_id="usr_donor_1",
                donor_name="Beta 2 Confectionery",
                food_name="Assorted Pastries & Muffins",
                food_category="Bakery",
                quantity_kg=8.5,
                expiry_time=now + timedelta(hours=2),
                storage_type="Room Temp",
                latitude=DEFAULT_CITY_LAT - 0.002,
                longitude=DEFAULT_CITY_LON + 0.015,
                status="AVAILABLE"
            ),
        ]

        for d in donations:
            create_donation(d)
        print(f"Successfully seeded {len(donations)} realistic donations near default coordinates ({DEFAULT_CITY_LAT}, {DEFAULT_CITY_LON}).")
    else:
        print(f"Sufficient donations already present ({len(existing_donations)} found). Skipping donation seed.")

if __name__ == "__main__":
    seed_database()
    print("Database seeding completed.")