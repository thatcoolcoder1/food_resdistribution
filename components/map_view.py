import streamlit as st
import folium
from streamlit_folium import st_folium
from config import DEFAULT_CITY_LAT, DEFAULT_CITY_LON

# Marker colours per donation status
_DONATION_COLORS = {
    "AVAILABLE": "green",
    "MATCHED": "orange",
    "IN_TRANSIT": "blue",
    "DELIVERED": "gray",
    "EXPIRED": "red",
}

_ROUTE_COLOR = "#1E88E5"


def _coord(record, lat_key="latitude", lon_key="longitude"):
    """Return (lat, lon) as floats, or None when they are missing/unusable."""
    try:
        lat = float(record.get(lat_key))
        lon = float(record.get(lon_key))
    except (TypeError, ValueError):
        return None
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        return None
    return lat, lon


def _route_points(route_plan):
    """Extract ordered (lat, lon) points from a route plan's stops."""
    points = []
    for stop in (route_plan or {}).get("stops", []) or []:
        if isinstance(stop, dict):
            point = _coord(stop, "latitude", "longitude") or _coord(stop, "lat", "lng")
        elif isinstance(stop, (list, tuple)) and len(stop) >= 2:
            point = _coord({"latitude": stop[0], "longitude": stop[1]})
        else:
            point = None
        if point:
            points.append(point)
    return points


def render_distribution_map(donations, recipients=None, route_plan=None):
    """Render a Folium map showing donors (food listings), recipients, and the route.

    Args:
        donations: donation records with latitude/longitude/status.
        recipients: optional user records (role RECIPIENT) to plot.
        route_plan: optional output of solve_vehicle_routing(); its ``stops``
            entries must carry coordinates for the route line to be drawn.
    """
    donors = [d for d in donations or [] if _coord(d)]
    recipients = [r for r in recipients or [] if _coord(r)]
    route_points = _route_points(route_plan)

    if recipients:
        center = [
            sum(_coord(r)[0] for r in recipients) / len(recipients),
            sum(_coord(r)[1] for r in recipients) / len(recipients),
        ]
    else:
        center = [DEFAULT_CITY_LAT, DEFAULT_CITY_LON]

    m = folium.Map(location=center, zoom_start=13)

    # ── Donors / food listings ────────────────────────────────────
    donation_layer = folium.FeatureGroup(name="🍽️ Donations", show=True)
    for d in donors:
        lat, lon = _coord(d)
        status = str(d.get("status", "AVAILABLE")).upper()
        folium.Marker(
            [lat, lon],
            popup=(
                f"<b>{d.get('food_name', 'Listing')}</b><br>"
                f"{d.get('quantity_kg', '?')} kg — {status}<br>"
                f"{d.get('donor_name', '')}"
            ),
            tooltip=d.get("food_name", "Donation"),
            icon=folium.Icon(color=_DONATION_COLORS.get(status, "gray"), icon="info-sign"),
        ).add_to(donation_layer)
    donation_layer.add_to(m)

    # ── Recipients ────────────────────────────────────────────────
    recipient_layer = folium.FeatureGroup(name="🤝 Recipients", show=True)
    for r in recipients:
        lat, lon = _coord(r)
        folium.Marker(
            [lat, lon],
            popup=(
                f"<b>{r.get('name', 'Recipient')}</b><br>"
                f"{r.get('address', '')}<br>"
                f"{r.get('contact_email', '')}"
            ),
            tooltip=r.get("name", "Recipient"),
            icon=folium.Icon(color="purple", icon="home"),
        ).add_to(recipient_layer)
    recipient_layer.add_to(m)

    # ── Optimised route ───────────────────────────────────────────
    if len(route_points) >= 2:
        route_layer = folium.FeatureGroup(name="🚚 Optimised Route", show=True)
        folium.PolyLine(
            route_points,
            color=_ROUTE_COLOR,
            weight=5,
            opacity=0.8,
            tooltip=(
                f"{route_plan.get('total_distance_km', '?')} km, "
                f"{route_plan.get('total_time_minutes', '?')} min"
            ),
        ).add_to(route_layer)

        # Numbered stops in visiting order
        for order, (lat, lon) in enumerate(route_points, start=1):
            folium.Marker(
                [lat, lon],
                popup=f"Stop {order}",
                tooltip=f"Stop {order}",
                icon=folium.DivIcon(
                    html=(
                        '<div style="font-size:11px;font-weight:700;color:#fff;'
                        'background:#1E88E5;border-radius:50%;width:20px;height:20px;'
                        'line-height:20px;text-align:center;">'
                        f'{order}</div>'
                    )
                ),
            ).add_to(route_layer)
        route_layer.add_to(m)

        # Fit the view to everything on the map
        m.fit_bounds(route_points)

    folium.LayerControl(collapsed=False).add_to(m)

    st_folium(m, width=None, height=520, use_container_width=True, returned_objects=[])

    legend = "🟢 Available · 🟠 Matched · 🔵 In transit · ⚪ Delivered · 🔴 Expired · 🟣 Recipient"
    if len(route_points) >= 2:
        legend += " · 🔷 Optimised route"
    st.caption(legend)
