"""
ui/city_selector.py
Step 1: Lets user pick a monitored city.
Displays city on map and shows active shipment count.
"""

import streamlit as st
from config import MONITORED_CITIES, CITY_COORDINATES


def render_city_selector():
    """
    Renders the city selection sidebar widget.
    Returns selected city name (str).
    """
    st.sidebar.markdown("## 🏙️ Select City")
    st.sidebar.markdown(
        "Filter shipments passing through a city.")

    city = st.sidebar.selectbox(
        "Monitored City",
        options=["All Cities"] + MONITORED_CITIES,
        index=0,
        key="city_selector"
    )

    if city == "All Cities":
        st.sidebar.info(
            "Showing all shipments across India.")
        return None

    coords = CITY_COORDINATES.get(city, {})
    if coords:
        st.sidebar.markdown(
            f"📍 **{city}**  "
            f"`{coords['lat']:.4f}°N, "
            f"{coords['lng']:.4f}°E`")

    return city


def render_city_stats(city, shipments):
    """
    Show quick stats for the selected city.
    """
    if not city:
        return

    routes_through = [
        s for s in shipments
        if city in s.get("cities_on_route", [])
    ]

    c1, c2, c3 = st.columns(3)
    c1.metric("Shipments via " + city,
              len(routes_through))

    in_transit = sum(
        1 for s in routes_through
        if s.get("status") == "IN_TRANSIT")
    c2.metric("In Transit", in_transit)

    high_prio = sum(
        1 for s in routes_through
        if s.get("priority") == "HIGH")
    c3.metric("High Priority", high_prio)
