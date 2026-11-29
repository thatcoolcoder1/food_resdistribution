# Food Expiry Redistribution Network

A food redistribution platform that connects food donors (surplus food listings) with recipient food banks/NGOs (claims). Built with **Streamlit** + **Supabase** (PostgreSQL), with Python business logic for matching, urgency scoring, routing, and a subscription paywall.

---

## Table of Contents

- [Features](#features)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Database Schema](#database-schema)
- [Demo Accounts](#demo-accounts)
- [Subscription Paywall](#subscription-paywall)
- [Running the App](#running-the-app)
- [Running Tests](#running-tests)
- [Environment Variables](#environment-variables)
- [License](#license)

---

## Features

### Core User Flow
- **Role-based authentication** — DONOR, RECIPIENT, LOGISTICS, ADMIN login via email/password
- **Demo user seeding** — `setup_demo_users.py` creates test users on first run; `app.py` auto-ensures demo users exist
- **In-memory fallback** — if Supabase credentials are missing/unavailable, the app falls back to in-memory storage

### Donor Portal (`components/donor_view.py`)
- List surplus food items with: name, category (Prepared/Produce/Bakery/Dairy/Other), quantity (kg), expiry time, storage type, pickup address, latitude/longitude
- View your active listings (all donations) with status (AVAILABLE, MATCHED, etc.)

### Recipient Portal (`components/recipient_view.py`)
- Organization selector + category preference checkboxes (Prepared Meals, Fresh Produce, Bakery, Dairy, Other)
- Storage capability selector (Room Temp / Refrigerated / Frozen)
- **Intelligent match recommendations** — ranked list of nearby, suitable donations
- **Subscription paywall** — active subscription required to claim food:
  - ✅ Active: success banner + enabled Claim button
  - ❌ Not active: warning banner + disabled Claim button ("Subscription required to claim food")
- Subscribe/Renew button (₹999 / 30 days, Basic plan) stored in DB
- **Diverse category recommendations** — nutritional variety suggestions
- Match score percentage, urgency level (CRITICAL/HIGH/MEDIUM/LOW/NORMAL), distance, urgency details

### Admin / Logistics Portal (`components/admin_view.py`)
- Claim management (approve/reject claim statuses)
- Routing/dispatch support

### Matching Engine (`engine/matching.py`)
- `get_ranked_matches_for_recipient()` — filters unsuitable listings (unknown category, excluded category, incompatible storage, expired, zero quantity), scores by:
  - Distance (20%)
  - Urgency score (40%) — based on hours-to-expiry × storage multiplier × category multiplier
  - Category match (25%)
  - Quantity (15%)
- Sorted by match score descending
- `get_logistics_matching_report()` — structured logistics dispatch report with recommended actions (IMMEDIATE/TODAY/THIS_WEEK/ASAP)
- `get_category_based_recommendations()` — diversity recommendations for nutritional balance

### Urgency Engine (`engine/urgency.py`)
- Storage multipliers: Frozen (0.3), Refrigerated (0.6), Room Temp (1.0)
- Category base urgency: Prepared (1.2), Dairy (1.1), Produce (1.0), Bakery (0.9), Other (1.0)
- Urgency thresholds: CRITICAL <2h, HIGH <6h, MEDIUM <12h, LOW <24h, NORMAL >24h

### Category Matching (`engine/category_matching.py`)
- Category match scoring, storage compatibility check, recipient preference weighting

### Routing (`engine/routing.py`)
- Route optimization for logistics dispatch

### Geo Utilities (`utils/geo.py`)
- Haversine distance calculation between coordinates

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend/UI | Streamlit ≥1.30.0 |
| Backend language | Python 3 |
| Database | Supabase (PostgreSQL) |
| ORM/Validation | Pydantic ≥2.6.0 |
| Environment | python-dotenv ≥1.0.0 |
| Geo | geopy ≥2.4.0, haversine |
| Maps | streamlit-folium, folium, googlemaps |
| Charts/Analytics | plotly ≥5.18.0, pandas, numpy, scikit-learn |
| Route optimization | ortools ≥9.8.0 |
| Auth | Custom JWT-free session-based (Streamlit session state) |

See `requirements.txt` for full pinned versions.

---

## Project Structure

```
food_redistribution/
├── app.py                      # Streamlit entry point; demo user seeding + page routing
├── config.py                   # Env config: SUPABASE_URL, SUPABASE_KEY, GOOGLE_MAPS_API_KEY, city coords
├── requirements.txt            # Python dependencies
├── add_subscription_columns.sql# SQL migration to add subscription columns to users table
├── setup_demo_users.py         # Seed demo users (donor, recipients, logistics, admin)
├── test_ai27_inline.py         # Paywall + matching integration tests
├── test_claim.py               # Claim flow tests
├── test_services.py            # Services unit tests
├── test_validators.py          # Model validator tests
├── backend/
│   ├── __init__.py
│   ├── models.py               # Pydantic models: User, LoginRequest, Donation, Claim, MatchRecommendation, RoutePlan
│   ├── db.py                   # Supabase client factory: get_supabase_client()
│   ├── schema.sql              # Full DB schema (users, donations, claims, routes)
│   └── services.py             # Business logic: auth, donations, claims, subscriptions, paywall, users
├── components/
│   ├── __init__.py
│   ├── navbar.py               # App navigation bar
│   ├── login_view.py           # Login page + require_login guard
│   ├── donor_view.py           # Donor portal (list food, view listings)
│   ├── recipient_view.py       # Recipient portal (matches, subscribe, claim)
│   ├── admin_view.py           # Admin/logistics portal (claims, routing)
│   └── map_view.py             # Map-based geo view
├── engine/
│   ├── __init__.py
│   ├── matching.py             # Ranked match engine + logistics report
│   ├── urgency.py              # Urgency scoring with storage/category multipliers
│   ├── category_matching.py    # Category match + storage compatibility
│   └── routing.py              # Logistics route optimization
└── utils/
    ├── __init__.py
    ├── geo.py                  # Haversine distance
    └── mock_data.py            # Mock data helpers
```

---

## Database Schema

Defined in `backend/schema.sql` and `add_subscription_columns.sql`:

| Table | Key Columns |
|-------|-----------|
| `users` | id (UUID PK), name, role (DONOR/RECIPIENT/LOGISTICS/ADMIN), address, latitude, longitude, contact_email, password_hash, **subscription_status** (default unsubscribed), **subscription_expiry**, **subscription_plan** (default basic), created_at |
| `donations` | id (UUID PK), donor_id → users.id, donor_name, food_name, food_category, quantity_kg, expiry_time, storage_type, latitude, longitude, status (AVAILABLE/MATCHED/IN_TRANSIT/DELIVERED/EXPIRED), created_at |
| `claims` | id (UUID PK), donation_id → donations.id, recipient_id → users.id, allocated_quantity_kg, status (PENDING/IN_TRANSIT/COMPLETED), claimed_at |
| `routes` | id (UUID PK), driver_id → users.id, waypoint_order (JSONB), estimated_distance_km, created_at |

Run `add_subscription_columns.sql` in Supabase SQL Editor if your `users` table predates the subscription columns:

```sql
ALTER TABLE users ADD COLUMN IF NOT EXISTS subscription_status TEXT DEFAULT 'unsubscribed';
ALTER TABLE users ADD COLUMN IF NOT EXISTS subscription_expiry TIMESTAMP WITH TIME ZONE;
ALTER TABLE users ADD COLUMN IF NOT EXISTS subscription_plan TEXT DEFAULT 'basic';
ALTER TABLE users ADD COLUMN IF NOT EXISTS password_hash TEXT;
```

---

## Demo Accounts

Seeded by `setup_demo_users.py` and `app.py` (`ensure_demo_users`):

| Role | Email | Password | Subscription |
|------|-------|----------|--------------|
| Donor | donor@test.com | donor123 | N/A |
| Recipient | recipient@test.com (Hope Food Bank) | recipient123 | ✅ Paid |
| Recipient | foodrescue@test.com (Food Rescue Malaysia Updated) | recipient123 | ✅ Paid |
| Logistics | logistics@test.com | admin123 | N/A |
| Admin | admin@test.com | admin123 | N/A |

To make a recipient unsubscribed (test the paywall):

```sql
UPDATE users
SET subscription_status = 'unsubscribed', subscription_expiry = NULL
WHERE contact_email = 'foodrescue@test.com';
```

---

## Subscription Paywall

Implemented in `backend/services.py`:

- `check_subscription_active(user_id)` → `(bool, str)` — checks `subscription_status == "paid"` and `subscription_expiry` not in the past
- `claim_donation()` — calls `check_subscription_active()` first; raises `PermissionError` if inactive
- `subscribe_user(user_id, plan, months)` — sets status to `paid`, expiry = now + months × 30 days; stored in DB + `_pending_subscriptions` cache fallback
- Recipient UI shows a green success banner (active) or red warning banner (inactive), and disables the Claim button when unsubscribed

Column name in Supabase: `subscription_status` | Value for unsubscribed: `"unsubscribed"` | Default: `"unsubscribed"`

---

## Running the App

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure environment** — create a `.env` in the project root:
   ```
   SUPABASE_URL=your_supabase_project_url
   SUPABASE_KEY=your_supabase_anon_key
   GOOGLE_MAPS_API_KEY=optional
   DEFAULT_CITY_LAT=28.4744
   DEFAULT_CITY_LON=77.5040
   ```

3. **Run the migration** (if subscription columns are missing):
   ```sql
   -- Run add_subscription_columns.sql in Supabase SQL Editor
   ```

4. **Start Streamlit:**
   ```bash
   streamlit run app.py
   ```

   Without Supabase credentials, the app runs in in-memory mode (data resets on restart).

---

## Running Tests

```bash
# All tests
python -m pytest test_*.py -v

# Paywall integration tests
python test_ai27_inline.py

# Claim flow tests
python test_claim.py

# Services unit tests
python test_services.py

# Validator tests
python test_validators.py
```

---

## Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `SUPABASE_URL` | Yes | — | Supabase project URL |
| `SUPABASE_KEY` | Yes | — | Supabase anon/public key |
| `GOOGLE_MAPS_API_KEY` | No | — | Google Maps API key for geo features |
| `DEFAULT_CITY_LAT` | No | `28.4744` | Default city latitude |
| `DEFAULT_CITY_LON` | No | `77.5040` | Default city longitude |

---

## License

Internal project — no license specified.
