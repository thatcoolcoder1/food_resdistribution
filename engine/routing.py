
from config import DEFAULT_CITY_LAT, DEFAULT_CITY_LON
from utils.geo import haversine_distance


def solve_vehicle_routing(donations):
    """Placeholder for OR-Tools solver.

    Returns a route that starts at the depot (default city centre) and visits
    each donation pickup in input order, so the map can draw the line. Replace
    the waypoint ordering with the real OR-Tools solution when available.
    """
    depot = {
        "label": "Depot",
        "latitude": DEFAULT_CITY_LAT,
        "longitude": DEFAULT_CITY_LON,
    }
    pickups = [
        {
            "label": d.get("donor_name") or d.get("food_name") or "Pickup",
            "latitude": d.get("latitude"),
            "longitude": d.get("longitude"),
        }
        for d in donations or []
        if isinstance(d.get("latitude"), (int, float))
        and isinstance(d.get("longitude"), (int, float))
    ]

    stops = [depot] + pickups
    total_distance = 0.0
    for a, b in zip(stops, stops[1:]):
        total_distance += haversine_distance(
            a["latitude"], a["longitude"], b["latitude"], b["longitude"]
        )

    # Rough estimate at ~20 km/h average city speed, plus 5 min per stop
    total_minutes = (total_distance / 20.0) * 60 + max(len(stops) - 1, 0) * 5

    return {
        "driver_id": "DRIVER_01",
        "waypoint_order": [s["label"] for s in stops],
        "total_distance_km": round(total_distance, 2),
        "total_time_minutes": round(total_minutes, 1),
        "stops": stops,
    }
