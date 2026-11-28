"""Smoke test for FS-2.12 map visualization.

Captures the Folium Map that render_distribution_map hands to st_folium and
asserts on its layers/markers, so we can verify the map without a browser.
"""
import folium

import components.map_view as map_view
from engine.routing import solve_vehicle_routing
from config import DEFAULT_CITY_LAT, DEFAULT_CITY_LON

captured = {}


def fake_st_folium(m, **kwargs):
    captured["map"] = m
    return {}


# Replace Streamlit renderers with no-ops so the module runs in bare mode
map_view.st_folium = fake_st_folium
map_view.st.caption = lambda *a, **k: None


def render(**kwargs):
    map_view.render_distribution_map(**kwargs)
    m = captured["map"]
    markers = [c for c in _walk(m) if isinstance(c, folium.Marker)]
    polylines = [c for c in _walk(m) if isinstance(c, folium.PolyLine)]
    groups = [c for c in _walk(m) if isinstance(c, folium.FeatureGroup)]
    return markers, polylines, groups


def _walk(node):
    """Yield every folium element contained in ``node`` (recursively)."""
    children = getattr(node, "_children", {}) or {}
    for child in children.values():
        yield child
        yield from _walk(child)


lat, lon = DEFAULT_CITY_LAT, DEFAULT_CITY_LON
donations = [
    {"id": "d1", "food_name": "Biryani Box", "quantity_kg": 10.0, "status": "AVAILABLE",
     "latitude": lat + 0.001, "longitude": lon + 0.002, "donor_name": "Donor A"},
    {"id": "d2", "food_name": "Fruit Basket", "quantity_kg": 5.0, "status": "MATCHED",
     "latitude": lat - 0.003, "longitude": lon - 0.004, "donor_name": "Donor B"},
]
recipients = [
    {"id": "u1", "name": "Community Food Bank", "role": "RECIPIENT",
     "latitude": lat + 0.002, "longitude": lon + 0.003,
     "address": "Knowledge Park III", "contact_email": "info@fb.org"},
]
route_plan = solve_vehicle_routing(donations)


def test_full_render():
    markers, polylines, groups = render(
        donations=donations, recipients=recipients, route_plan=route_plan
    )
    print("\n🔧 Full render (donations + recipients + route)")
    print(f"   feature groups : {len(groups)}")
    print(f"   markers        : {len(markers)}")
    print(f"   polylines      : {len(polylines)}")
    # 2 donors + 1 recipient + 3 route stops (depot + 2 pickups) = 6 markers, 1 route polyline
    assert len(markers) == 6, f"expected 6 markers, got {len(markers)}"
    assert len(polylines) == 1, f"expected 1 route polyline, got {len(polylines)}"
    assert len(groups) == 3, f"expected 3 layers (donations/recipients/route), got {len(groups)}"
    print("✅ Full render OK")


def test_donations_only():
    markers, polylines, groups = render(donations=donations)
    print("\n🔧 Donations-only render")
    print(f"   markers    : {len(markers)}")
    print(f"   polylines  : {len(polylines)}")
    assert len(markers) == 2, f"expected 2 donor markers, got {len(markers)}"
    assert len(polylines) == 0, f"expected no route polyline, got {len(polylines)}"
    print("✅ Donations-only render OK")


def test_empty():
    markers, polylines, groups = render(donations=[])
    print("\n🔧 Empty render")
    print(f"   markers: {len(markers)}  polylines: {len(polylines)}")
    assert len(markers) == 0 and len(polylines) == 0
    print("✅ Empty render OK (no crash)")


def test_bad_coords():
    markers, _, _ = render(donations=[
        {"id": "x", "food_name": "Bad", "quantity_kg": 1,
         "status": "AVAILABLE", "latitude": "n/a", "longitude": None},
    ])
    print("\n🔧 Bad-coordinate render")
    print(f"   markers: {len(markers)} (expected 0)")
    assert len(markers) == 0
    print("✅ Bad coordinates skipped silently")


def test_route_ordering():
    stops = route_plan["stops"]
    print("\n🔧 Route plan")
    print(f"   stops          : {[s['label'] for s in stops]}")
    print(f"   total distance : {route_plan['total_distance_km']} km")
    print(f"   total time     : {route_plan['total_time_minutes']} min")
    assert stops[0]["label"] == "Depot"
    assert len(stops) == 3  # depot + 2 pickups
    assert route_plan["total_distance_km"] > 0
    print("✅ Route plan OK")


test_full_render()
test_donations_only()
test_empty()
test_bad_coords()
test_route_ordering()
print("\n🎉 All FS-2.12 map visualization checks passed!")
