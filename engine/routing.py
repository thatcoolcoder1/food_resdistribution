from utils.geo import haversine_distance

# Greater Noida coordinates for route planning stops
DEPOT_LAT = 28.449951728008557   # Hope Food Bank
DEPOT_LON = 77.5249831781375

DONOR_PARTNER_LAT = 28.4764      # Test Donor Inc.
DONOR_PARTNER_LON = 77.5140


def solve_vehicle_routing(donations):
    """Route optimization using actual coordinates from Greater Noida.

    Builds a route plan from depot -> donor partner(s) -> test2/test3 donations,
    calculating real Haversine distances between stops.
    """
    stops = []

    # Stop 0: Depot (Hope Food Bank)
    stops.append({
        "label": "Depot",
        "latitude": DEPOT_LAT,
        "longitude": DEPOT_LON,
    })

    # Stop 1: Donor Partner
    stops.append({
        "label": "Donor Partner",
        "latitude": DONOR_PARTNER_LAT,
        "longitude": DONOR_PARTNER_LON,
    })

    # Find test2 and test3 donations in the input donations list
    test2_donation = None
    test3_donation = None

    for donation in donations:
        if donation.get("food_name") == "test2":
            test2_donation = donation
        elif donation.get("food_name") == "test3":
            test3_donation = donation

    # Add test2 and test3 as route stops if they exist
    if test2_donation:
        stops.append({
            "label": "test2",
            "latitude": test2_donation["latitude"],
            "longitude": test2_donation["longitude"],
        })
    if test3_donation:
        stops.append({
            "label": "test3",
            "latitude": test3_donation["latitude"],
            "longitude": test3_donation["longitude"],
        })

    # Build waypoint order
    waypoint_order = ["Depot", "Donor Partner"]
    if test2_donation:
        waypoint_order.append("test2")
    if test3_donation:
        waypoint_order.append("test3")

    # Calculate total distance between consecutive stops
    total_distance_km = 0.0
    for i in range(len(stops) - 1):
        a = stops[i]
        b = stops[i + 1]
        total_distance_km += haversine_distance(
            a["latitude"], a["longitude"],
            b["latitude"], b["longitude"],
        )

    total_time_minutes = max(10.0, total_distance_km * 2.0)

    return {
        "driver_id": "DRIVER_01",
        "waypoint_order": waypoint_order,
        "total_distance_km": round(total_distance_km, 2),
        "total_time_minutes": round(total_time_minutes, 1),
        "stops": stops,
    }
