"""
ui/map_view.py
Live Folium map showing shipment routes,
disruption zones, and city markers.
"""

import folium
import streamlit as st
from streamlit_folium import st_folium
from folium.plugins import MarkerCluster
from config import CITY_COORDINATES


RISK_COLORS = {
    "CRITICAL": "red",
    "HIGH":     "orange",
    "MEDIUM":   "beige",
    "LOW":      "green",
    "SAFE":     "blue"
}

MODE_COLORS = {
    "TRUCK": "#e74c3c",
    "TRAIN": "#3498db",
    "SHIP":  "#2ecc71"
}


def render_map(shipments, at_risk_ids=None,
               disruptions=None,
               selected_city=None,
               height=500):
    """
    Renders an interactive Folium map.
    - All shipment routes as polylines
    - Disruption zones as circles
    - City markers
    - AT RISK routes highlighted in red
    """
    at_risk_ids = at_risk_ids or set()
    disruptions = disruptions or []

    # Center on India
    if selected_city and selected_city in CITY_COORDINATES:
        c = CITY_COORDINATES[selected_city]
        center = [c["lat"], c["lng"]]
        zoom   = 7
    else:
        center = [20.5937, 78.9629]
        zoom   = 5

    m = folium.Map(
        location=center,
        zoom_start=zoom,
        tiles="CartoDB positron")

    html_pulse = """
    <style>
    .pulse {
      width: 20px; height: 20px;
      background-color: #e74c3c;
      border-radius: 50%;
      box-shadow: 0 0 0 rgba(231,76,60, 0.4);
      animation: pulse 2s infinite;
    }
    @keyframes pulse {
      0% { box-shadow: 0 0 0 0 rgba(231,76,60, 0.7); }
      70% { box-shadow: 0 0 0 20px rgba(231,76,60, 0); }
      100% { box-shadow: 0 0 0 0 rgba(231,76,60, 0); }
    }
    </style>
    <div class='pulse'></div>
    """

    marker_cluster = MarkerCluster().add_to(m)

    # ── City markers ──
    for city, coords in CITY_COORDINATES.items():
        folium.CircleMarker(
            location=[coords["lat"], coords["lng"]],
            radius=5, color="#555", fill=True,
            fill_color="#fff", fill_opacity=0.9,
            tooltip=city
        ).add_to(m)

    # ── Shipment routes ──
    for s in shipments:
        coords  = s.get("route_coordinates", [])
        if len(coords) < 2:
            continue

        sid      = s.get("id","")
        is_risk  = sid in at_risk_ids
        mode     = s.get("mode","TRUCK")
        color    = ("red" if is_risk else MODE_COLORS.get(mode,"grey"))
        weight   = 4 if is_risk else 2
        opacity  = 0.9 if is_risk else 0.5
        dash     = (None if is_risk else "5, 5")

        pts = [[c["lat"], c["lng"]] for c in coords]
        tooltip = f"{'⚠️ AT RISK' if is_risk else '✅'} {sid} | {s.get('origin','')} → {s.get('destination','')}"

        orig_city = s.get("origin")
        dest_city = s.get("destination")
        
        # Origin marker in cluster
        if orig_city in CITY_COORDINATES:
            oc = CITY_COORDINATES[orig_city]
            mk_col = "red" if is_risk else "blue"
            folium.Marker(
                [oc["lat"], oc["lng"]],
                icon=folium.Icon(color=mk_col, icon="truck", prefix="fa"),
                tooltip=f"Origin: {orig_city} ({sid})"
            ).add_to(marker_cluster)

            if is_risk:
                folium.Marker(
                    [oc["lat"], oc["lng"]],
                    icon=folium.DivIcon(html=html_pulse),
                    tooltip=f"AT RISK: {orig_city}"
                ).add_to(m)

        # Dest marker (grey)
        if dest_city in CITY_COORDINATES:
            dc = CITY_COORDINATES[dest_city]
            folium.Marker(
                [dc["lat"], dc["lng"]],
                icon=folium.Icon(color="lightgray", icon="flag", prefix="fa"),
                tooltip=f"Destination: {dest_city}"
            ).add_to(m)

        line = folium.PolyLine(
            pts, color=color, weight=weight, opacity=opacity,
            tooltip=tooltip, dash_array=dash
        )
        line.add_to(m)

    # ── Disruption zones ──
    for d in disruptions:
        loc  = d.get("location","")
        if loc not in CITY_COORDINATES:
            continue
        c    = CITY_COORDINATES[loc]
        sev  = d.get("severity","HIGH")

        folium.Circle(
            [c["lat"], c["lng"]],
            radius=30000,
            color="orange",
            fill=True,
            fill_opacity=0.15,
            tooltip=f"⚠️ {d.get('type','')} — {loc} ({sev})"
        ).add_to(m)

        folium.Marker(
            [c["lat"], c["lng"]],
            icon=folium.Icon(color="orange", icon="exclamation-sign", prefix="glyphicon"),
            tooltip=f"🚨 {d.get('type','')} @ {loc}"
        ).add_to(m)

    # ── Legend ──
    legend_html = """
    <div style="position:fixed;bottom:30px;left:30px;
    z-index:1000;background:white;padding:10px;
    border-radius:8px;box-shadow:2px 2px 6px rgba(0,0,0,0.3);
    font-size:12px;">
    <b>Legend</b><br>
    🔴 At Risk Route<br>
    🚛 Truck Route<br>
    🚂 Train Route<br>
    ⚠️ Disruption Zone<br>
    </div>"""
    m.get_root().html.add_child(
        folium.Element(legend_html))

    st_folium(m, height=height,
              use_container_width=True)
