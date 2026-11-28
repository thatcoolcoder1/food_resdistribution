from backend.services import get_all_donations, get_all_users
from engine.urgency import compute_urgency_score
from utils.geo import haversine_distance
from config import DEFAULT_CITY_LAT, DEFAULT_CITY_LON

def get_ranked_matches_for_recipient(recipient_id: str, recipient_profile: dict = None) -> list:
    """Match available donations to a recipient, ranked by score.

    Uses the recipient's actual latitude/longitude from their user profile when
    available; falls back to the configured default city coordinates otherwise.
    """
    all_donations = get_all_donations(status_filter="AVAILABLE")

    # Determine recipient location: profile > default config
    if recipient_profile:
        rec_lat = recipient_profile.get("latitude", DEFAULT_CITY_LAT)
        rec_lon = recipient_profile.get("longitude", DEFAULT_CITY_LON)
    else:
        rec_lat, rec_lon = DEFAULT_CITY_LAT, DEFAULT_CITY_LON

    results = []
    for d in all_donations:
        dist = haversine_distance(rec_lat, rec_lon, d["latitude"], d["longitude"])
        urgency = compute_urgency_score(d["expiry_time"], d["storage_type"])

        # Simple scoring
        score = (1.0 / (dist + 1)) * 0.5 + (0.5 if urgency == "CRITICAL" else 0.2)

        results.append({
            "donation": d,
            "recipient_id": recipient_id,
            "match_score": min(score, 1.0),
            "urgency_level": urgency,
            "distance_km": round(dist, 2)
        })

    return sorted(results, key=lambda x: x["match_score"], reverse=True)
