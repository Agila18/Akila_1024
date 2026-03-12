"""
modules/route_matcher.py
GPS + Haversine-based route matching.
Checks if a disruption falls within range
of any shipment's route waypoints.
"""

import os
import sys
import math

sys.path.append(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

from config import CITY_COORDINATES, DISRUPTION_RADIUS_KM


def haversine_km(lat1, lng1, lat2, lng2):
    """Distance in km between two GPS points."""
    R    = 6371
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a    = (math.sin(dlat/2)**2
            + math.cos(math.radians(lat1))
            * math.cos(math.radians(lat2))
            * math.sin(dlng/2)**2)
    return R * 2 * math.atan2(
        math.sqrt(a), math.sqrt(1-a))


def get_disruption_radius(d_type, severity):
    """Return radius in km for disruption type + severity."""
    key = f"{d_type}_{severity}"
    if key in DISRUPTION_RADIUS_KM:
        return DISRUPTION_RADIUS_KM[key]
    # Try type only
    if d_type in DISRUPTION_RADIUS_KM:
        return DISRUPTION_RADIUS_KM[d_type]
    return 30  # default


def is_route_affected(shipment, disruption_lat,
                       disruption_lng, radius_km):
    """
    Check if any waypoint of a shipment route
    falls within the disruption radius.
    Returns (True/False, min_distance_km).
    """
    coords = shipment.get("route_coordinates", [])
    if not coords:
        # Fall back to city coords
        for city in shipment.get("cities_on_route",[]):
            c = CITY_COORDINATES.get(city, {})
            if c:
                coords.append(c)

    min_dist = float("inf")
    for pt in coords:
        d = haversine_km(
            pt["lat"], pt["lng"],
            disruption_lat, disruption_lng)
        if d < min_dist:
            min_dist = d

    affected = min_dist <= radius_km
    return affected, round(min_dist, 1)


def match_disruptions_to_shipments(
        shipments, disruptions):
    """
    For each disruption, check all shipments.
    Returns list of shipments with
    'disruptions_affecting' populated.
    """
    at_risk = []

    for shipment in shipments:
        ship_disruptions = []

        for d in disruptions:
            loc      = d.get("location","")
            coords   = CITY_COORDINATES.get(loc, {})
            if not coords:
                continue

            d_lat    = coords["lat"]
            d_lng    = coords["lng"]
            severity = d.get("severity","HIGH")
            d_type   = d.get("type","ROAD_BLOCK")
            radius   = get_disruption_radius(
                d_type, severity)

            affected, dist = is_route_affected(
                shipment, d_lat, d_lng, radius)

            if affected:
                ship_disruptions.append({
                    "disruption_type":     d_type,
                    "disruption_location": loc,
                    "disruption_severity": severity,
                    "distance_km":         dist,
                    "radius_km":           radius,
                    "headline":            d.get(
                        "source_headline",
                        d.get("headline","")),
                    "source":              d.get(
                        "source",""),
                    "source_url":          d.get(
                        "source_url",""),
                    "highways_affected":   [
                        shipment.get("highway","")]
                })

        if ship_disruptions:
            at_risk.append({
                **shipment,
                "disruptions_affecting": ship_disruptions
            })

    return at_risk
