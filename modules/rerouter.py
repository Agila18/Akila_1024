"""
modules/rerouter.py
Dijkstra-based rerouting using the NetworkX graph.
Finds best alternate route around a disruption.
"""

import os
import sys

try:
    from config import AVG_SPEED_KMPH
except ImportError:
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from config import AVG_SPEED_KMPH

from modules.network_graph import (
    build_graph, get_alternate_paths,
    get_shortest_path)


_GRAPH = None


def _get_graph():
    global _GRAPH
    if _GRAPH is None:
        _GRAPH = build_graph()
    return _GRAPH


def get_reroute_options(shipment, blocked_city,
                         top_k=3):
    """
    Given a shipment and the blocked city,
    compute alternate routes.
    Returns list of route option dicts.
    """
    G           = _get_graph()
    origin      = shipment.get("origin","")
    destination = shipment.get("destination","")
    mode        = shipment.get("mode","TRUCK")
    speed       = AVG_SPEED_KMPH.get(mode, 60)

    # Original shortest distance
    _, orig_km = get_shortest_path(G, origin, destination)

    alternates = get_alternate_paths(
        G, origin, destination,
        blocked_city, top_k)

    options = []
    for i, alt in enumerate(alternates):
        extra_km   = max(0, alt["km"] - orig_km)
        extra_hrs  = round(extra_km / speed, 2)
        options.append({
            "route_id":    f"ALT-{i+1}",
            "description": (
                f"Via {alt['via']}"),
            "avoids":      alt.get("avoids",""),
            "total_km":    alt["km"],
            "extra_km":    round(extra_km, 1),
            "extra_hours": extra_hrs,
            "path":        alt["path"],
            "feasibility": (
                "HIGH"   if extra_km < 100  else
                "MEDIUM" if extra_km < 200  else
                "LOW")
        })

    if not options:
        # Generic fallback if graph has no path
        options = [{
            "route_id":    "ALT-1",
            "description": (
                f"Alternate route avoiding "
                f"{blocked_city}"),
            "avoids":      blocked_city,
            "total_km":    orig_km + 100,
            "extra_km":    100,
            "extra_hours": round(100 / speed, 2),
            "path":        [origin, destination],
            "feasibility": "MEDIUM"
        }]

    return options


def get_delay_estimate(shipment, disruption,
                        distance_km):
    """
    Estimate delay hours based on disruption
    severity and distance from route.
    """
    sev_delay = {
        "CRITICAL": 8, "HIGH": 4,
        "MEDIUM": 2,   "LOW": 1
    }
    base = sev_delay.get(
        disruption.get("severity","HIGH"), 3)

    # Closer = more impact
    if distance_km < 10:
        multiplier = 1.5
    elif distance_km < 30:
        multiplier = 1.0
    else:
        multiplier = 0.5

    return round(base * multiplier, 1)
