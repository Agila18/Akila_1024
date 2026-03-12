"""
modules/network_graph.py
Builds a NetworkX graph of India's highway network.
Used by the rerouter to find alternate paths.
"""

import os
import sys
import math
import networkx as nx

sys.path.append(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

from config import CITY_COORDINATES


def haversine_km(lat1, lng1, lat2, lng2):
    R    = 6371
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a    = (math.sin(dlat/2)**2
            + math.cos(math.radians(lat1))
            * math.cos(math.radians(lat2))
            * math.sin(dlng/2)**2)
    return R * 2 * math.atan2(
        math.sqrt(a), math.sqrt(1-a))


# Highway connections (city pairs + highway name)
HIGHWAY_EDGES = [
    ("Mumbai",    "Pune",        "NH48",   150),
    ("Pune",      "Solapur",     "NH65",   250),
    ("Solapur",   "Hyderabad",   "NH65",   200),
    ("Hyderabad", "Nellore",     "NH65",   300),
    ("Nellore",   "Chennai",     "NH16",   170),
    ("Chennai",   "Vellore",     "NH48",   140),
    ("Vellore",   "Krishnagiri", "NH44",   100),
    ("Krishnagiri","Hosur",      "NH44",    50),
    ("Hosur",     "Bangalore",   "NH44",    40),
    ("Bangalore", "Kurnool",     "NH44",   260),
    ("Kurnool",   "Hyderabad",   "NH44",   210),
    ("Kochi",     "Coimbatore",  "NH544",  190),
    ("Coimbatore","Salem",       "NH544",  150),
    ("Salem",     "Bangalore",   "NH44",   300),
    ("Salem",     "Chennai",     "NH48",   340),
    ("Salem",     "Karur",       "NH544",  110),
    ("Karur",     "Trichy",      "NH38",    70),
    ("Trichy",    "Madurai",     "NH38",   130),
    ("Chennai",   "Madurai",     "NH38",   460),
    ("Delhi",     "Jaipur",      "NH48",   280),
    ("Jaipur",    "Mumbai",      "NH48",   1180),
    ("Mumbai",    "Nagpur",      "NH44",   830),
    ("Nagpur",    "Kolkata",     "NH44",   1070),
    ("Mumbai",    "Surat",       "NH48",   270),
    ("Surat",     "Vadodara",    "NH48",    98),
    ("Chennai",   "Trichy",      "NH38",   330),
    ("Bangalore", "Hubli",       "NH48",   420),
    ("Hubli",     "Belgaum",     "NH48",    95),
    ("Belgaum",   "Pune",        "NH48",   360),
    ("Hyderabad", "Warangal",    "NH65",   145),
    ("Hyderabad", "Vizag",       "NH65",   620),
    ("Vizag",     "Kolkata",     "NH16",   970),
    ("Chennai",   "Vellore",     "NH48",   140),
    ("Vellore",   "Dharmapuri",  "NH44",   120),
    ("Dharmapuri","Krishnagiri", "NH44",    50),
    ("Coimbatore","Karur",       "NH544",  100),
    ("Nashik",    "Pune",        "NH60",   210),
    ("Nashik",    "Mumbai",      "NH60",   165),
]


def build_graph():
    """
    Build a weighted NetworkX graph from
    city connections with km distances.
    """
    G = nx.Graph()

    # Add nodes (cities)
    for city, coords in CITY_COORDINATES.items():
        G.add_node(city,
                   lat=coords["lat"],
                   lng=coords["lng"])

    # Add edges (roads)
    for src, dst, hw, km in HIGHWAY_EDGES:
        G.add_edge(src, dst,
                   highway=hw,
                   weight=km,
                   km=km)

    return G


def get_shortest_path(G, origin, destination,
                       blocked_cities=None):
    """
    Find shortest path from origin to destination.
    Can block cities (e.g. disruption location).
    Returns (path_list, total_km) or (None, 0).
    """
    if blocked_cities:
        sub_nodes = [n for n in G.nodes()
                     if n not in blocked_cities
                     or n in (origin, destination)]
        G_sub = G.subgraph(sub_nodes)
    else:
        G_sub = G

    try:
        path = nx.shortest_path(
            G_sub, origin, destination,
            weight="weight")
        total_km = sum(
            G_sub[path[i]][path[i+1]]["km"]
            for i in range(len(path)-1))
        return path, round(total_km, 1)
    except (nx.NetworkXNoPath,
            nx.NodeNotFound):
        return None, 0


def get_alternate_paths(G, origin, destination,
                         blocked_city, top_k=3):
    """
    Get top_k alternate paths avoiding blocked_city.
    Returns list of {path, km, via} dicts.
    """
    alternates = []

    # 1. Path avoiding blocked city
    path, km = get_shortest_path(
        G, origin, destination, [blocked_city])
    if path:
        alternates.append({
            "path": path, "km": km,
            "via":  " → ".join(path),
            "avoids": blocked_city
        })

    # 2. Direct shortest (may pass through)
    path2, km2 = get_shortest_path(
        G, origin, destination)
    if path2 and path2 != (alternates[0]["path"]
                           if alternates else None):
        alternates.append({
            "path": path2, "km": km2,
            "via":  " → ".join(path2),
            "avoids": None
        })

    return alternates[:top_k]
