"""
modules/weather_fetcher.py
Fetches live weather from OpenWeatherMap
for cities on shipment routes.
"""

import os
import sys
import requests

sys.path.append(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

OWM_KEY = os.getenv("OPENWEATHER_API_KEY", "")
OWM_URL = "https://api.openweathermap.org/data/2.5/weather"

WEATHER_RISK_MAP = {
    "Thunderstorm": ("HIGH",   "ROAD_BLOCK"),
    "Drizzle":      ("LOW",    "ROAD_BLOCK"),
    "Rain":         ("MEDIUM", "FLOOD"),
    "Snow":         ("HIGH",   "ROAD_BLOCK"),
    "Fog":          ("MEDIUM", "ACCIDENT"),
    "Mist":         ("LOW",    "ACCIDENT"),
    "Haze":         ("LOW",    "ACCIDENT"),
    "Squall":       ("HIGH",   "ROAD_BLOCK"),
    "Tornado":      ("CRITICAL","ROAD_BLOCK"),
    "Clear":        ("LOW",    None),
    "Clouds":       ("LOW",    None)
}


def fetch_weather(city, lat, lng):
    """
    Fetch live weather for a city.
    Returns dict with condition and risk level.
    """
    if not OWM_KEY:
        return _mock_weather(city)

    try:
        params = {
            "lat":   lat,
            "lon":   lng,
            "appid": OWM_KEY,
            "units": "metric"
        }
        resp = requests.get(OWM_URL,
                            params=params,
                            timeout=10)
        if resp.status_code != 200:
            return _mock_weather(city)

        data    = resp.json()
        main    = data["weather"][0]["main"]
        desc    = data["weather"][0]["description"]
        temp    = data["main"]["temp"]
        humidity= data["main"]["humidity"]
        wind    = data["wind"]["speed"]

        severity, d_type = WEATHER_RISK_MAP.get(
            main, ("LOW", None))

        return {
            "city":       city,
            "condition":  main,
            "description":desc,
            "temp_c":     temp,
            "humidity":   humidity,
            "wind_kmh":   round(wind * 3.6, 1),
            "severity":   severity,
            "disruption_type": d_type,
            "source":     "OpenWeatherMap"
        }
    except Exception as e:
        print(f"Weather fetch error for {city}: {e}")
        return _mock_weather(city)


def fetch_route_weather(cities_on_route,
                        city_coords):
    """
    Fetch weather for all cities on a route.
    Returns list of weather dicts.
    """
    results = []
    for city in cities_on_route:
        coords = city_coords.get(city, {})
        lat = coords.get("lat", 13.0)
        lng = coords.get("lng", 80.0)
        w   = fetch_weather(city, lat, lng)
        results.append(w)
    return results


def get_worst_weather(weather_list):
    """Return the worst weather condition on route."""
    severity_rank = {
        "CRITICAL": 4, "HIGH": 3,
        "MEDIUM": 2,   "LOW": 1
    }
    if not weather_list:
        return None
    return max(weather_list,
               key=lambda w: severity_rank.get(
                   w.get("severity","LOW"), 0))


def _mock_weather(city):
    """Mock weather for demo / offline mode."""
    return {
        "city":           city,
        "condition":      "Rain",
        "description":    "moderate rain",
        "temp_c":         27.5,
        "humidity":       85,
        "wind_kmh":       18.0,
        "severity":       "MEDIUM",
        "disruption_type":"FLOOD",
        "source":         "mock"
    }
