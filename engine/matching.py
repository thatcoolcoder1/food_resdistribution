from backend.services import get_all_donations
from engine.urgency import compute_urgency_score
from utils.geo import haversine_distance

def get_ranked_matches_for_recipient(recipient_id: str) -> list:
    """Mock ranking engine."""
    all_donations = get_all_donations(status_filter="AVAILABLE")

    # Mock location for recipient
    rec_lat, rec_lon = 3.14, 101.69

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
