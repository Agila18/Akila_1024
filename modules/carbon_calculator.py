"""
modules/carbon_calculator.py
Calculates CO2 emissions for shipment routes
and alternate reroutes.
"""

import os
import sys
import math

sys.path.append(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

from config import EMISSION_FACTORS


def haversine_km(lat1, lng1, lat2, lng2):
    """Calculate distance in km between two GPS points."""
    R    = 6371
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a    = (math.sin(dlat/2)**2
            + math.cos(math.radians(lat1))
            * math.cos(math.radians(lat2))
            * math.sin(dlng/2)**2)
    return R * 2 * math.atan2(
        math.sqrt(a), math.sqrt(1-a))


def calculate_route_distance(route_coordinates):
    """
    Calculate total distance of a route
    from coordinate list.
    """
    total = 0.0
    for i in range(len(route_coordinates) - 1):
        p1 = route_coordinates[i]
        p2 = route_coordinates[i+1]
        total += haversine_km(
            p1["lat"], p1["lng"],
            p2["lat"], p2["lng"])
    return round(total, 2)


def calculate_emissions(distance_km,
                         mode="TRUCK",
                         cargo_tons=1):
    """
    Calculate CO2 emissions for a shipment.
    Returns kg of CO2.
    factor = kg CO2 per tonne-km
    """
    factor = EMISSION_FACTORS.get(mode, 0.062)
    co2_kg = factor * cargo_tons * distance_km
    return round(co2_kg, 2)


def compare_emissions(original_distance_km,
                       alternate_distance_km,
                       mode="TRUCK",
                       cargo_tons=1):
    """
    Compare CO2 of original vs alternate route.
    Returns dict with both values and difference.
    """
    orig_co2 = calculate_emissions(
        original_distance_km, mode, cargo_tons)
    alt_co2  = calculate_emissions(
        alternate_distance_km, mode, cargo_tons)
    delta    = round(alt_co2 - orig_co2, 2)

    return {
        "original_km":      original_distance_km,
        "alternate_km":     alternate_distance_km,
        "original_co2_kg":  orig_co2,
        "alternate_co2_kg": alt_co2,
        "delta_co2_kg":     delta,
        "is_greener":       delta < 0,
        "mode":             mode,
        "cargo_tons":       cargo_tons
    }


def get_shipment_carbon_report(shipment):
    """
    Full carbon report for a single shipment.
    """
    coords = shipment.get("route_coordinates", [])
    mode   = shipment.get("mode", "TRUCK")
    tons   = shipment.get("cargo_tons", 1)

    dist   = (calculate_route_distance(coords)
              if len(coords) >= 2 else 0)
    co2    = calculate_emissions(dist, mode, tons)

    return {
        "shipment_id":   shipment.get("id",""),
        "route":         (
            f"{shipment.get('origin','')} → "
            f"{shipment.get('destination','')}"),
        "mode":          mode,
        "cargo_tons":    tons,
        "distance_km":   dist,
        "co2_kg":        co2,
        "co2_per_ton":   round(co2/tons, 2)
                         if tons > 0 else 0
    }
