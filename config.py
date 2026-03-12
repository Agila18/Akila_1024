import os
from dotenv import load_dotenv

load_dotenv()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")
OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY", "")
GOOGLE_MAPS_API_KEY = os.getenv("GOOGLE_MAPS_API_KEY", "")
TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN", "")
TWILIO_FROM_NUMBER = os.getenv("TWILIO_FROM_NUMBER", "")
SENDGRID_API_KEY = os.getenv("SENDGRID_API_KEY", "")
SENDGRID_FROM_EMAIL = os.getenv("SENDGRID_FROM_EMAIL", "")
DEMO_MODE = os.getenv("DEMO_MODE", "False").lower() == "true"

CITY_COORDINATES = {
    "Mumbai":      {"lat": 18.9388, "lng": 72.8353},
    "Delhi":       {"lat": 28.6139, "lng": 77.2090},
    "Chennai":     {"lat": 13.0827, "lng": 80.2707},
    "Bangalore":   {"lat": 12.9716, "lng": 77.5946},
    "Pune":        {"lat": 18.5204, "lng": 73.8567},
    "Hyderabad":   {"lat": 17.3850, "lng": 78.4867},
    "Kolkata":     {"lat": 22.5726, "lng": 88.3639},
    "Jaipur":      {"lat": 26.9124, "lng": 75.7873},
    "Nashik":      {"lat": 19.9975, "lng": 73.7898},
    "Nagpur":      {"lat": 21.1458, "lng": 79.0882},
    "Surat":       {"lat": 21.1702, "lng": 72.8311},
    "Krishnagiri": {"lat": 12.5100, "lng": 78.2100},
    "Coimbatore":  {"lat": 11.0168, "lng": 76.9558},
    "Vellore":     {"lat": 12.9165, "lng": 79.1325},
    "Salem":       {"lat": 11.6643, "lng": 78.1460},
    "Kochi":       {"lat": 9.9312,  "lng": 76.2673},
    "Lonavala":    {"lat": 18.7481, "lng": 73.4072},
    "Vizag":       {"lat": 17.6868, "lng": 83.2185},
    "Karur":       {"lat": 10.9601, "lng": 78.0766},
    "Madurai":     {"lat": 9.9252,  "lng": 78.1198},
    "Trichy":      {"lat": 10.7905, "lng": 78.7047},
    "Thanjavur":   {"lat": 10.7870, "lng": 79.1378},
    "Dharmapuri":  {"lat": 12.1211, "lng": 78.1582},
    "Hosur":       {"lat": 12.7409, "lng": 77.8253},
    "Nellore":     {"lat": 14.4426, "lng": 79.9865},
    "Vijayawada":  {"lat": 16.5062, "lng": 80.6480},
    "Warangal":    {"lat": 17.9784, "lng": 79.5941},
    "Hubli":       {"lat": 15.3647, "lng": 75.1240},
    "Belgaum":     {"lat": 15.8497, "lng": 74.4977},
    "Solapur":     {"lat": 17.6599, "lng": 75.9064},
}

AVG_SPEED_KMPH = {
    "TRUCK": 60, "TRAIN": 80, "SHIP": 30
}

EMISSION_FACTORS = {
    "TRUCK": 0.062, "TRAIN": 0.011, "SHIP": 0.008
}

CARGO_PRIORITY = {
    "Pharmaceutical": 5, "Medical": 5, "Food": 4, 
    "Electronics": 3, "FMCG": 3, "Automobile": 3, 
    "General": 2
}

MODE_MAP      = {"TRUCK": 3, "TRAIN": 2, "SHIP": 1}
SEVERITY_MAP  = {"CRITICAL": 4, "HIGH": 3,
                 "MEDIUM": 2,   "LOW": 1}
DISRUPTION_MAP = {
    "FLOOD": 1,      "ACCIDENT": 2,
    "STRIKE": 3,     "PORT_CONGESTION": 4,
    "ROAD_BLOCK": 5, "BRIDGE_COLLAPSE": 6,
    "LANDSLIDE": 7,  "WILDLIFE": 8,
    "POLITICAL_BLOCK": 9
}

DISRUPTION_RADIUS_KM = {
    "FLOOD_CRITICAL": 80,    "FLOOD_HIGH": 60,
    "FLOOD_MEDIUM": 40,      "ACCIDENT_HIGH": 20,
    "ACCIDENT_MEDIUM": 10,   "PORT_CONGESTION": 15,
    "STRIKE": 10,            "BRIDGE_COLLAPSE": 30,
    "LANDSLIDE_HIGH": 50,    "WILDLIFE": 5,
    "POLITICAL_BLOCK": 10,   "ROAD_BLOCK": 15
}

MONITORED_CITIES = list(CITY_COORDINATES.keys())

VEHICLE_EMISSIONS = {"truck": 0.258, "train": 0.041, "air": 0.602}

RISK_WEIGHTS = {"severity": 0.35, "proximity": 0.25, "cargo": 0.25, "weather": 0.15}

DISRUPTION_TYPES = [
    "FLOOD", "ACCIDENT", "STRIKE", "ROAD_CLOSURE", "HEAVY_TRAFFIC", 
    "STORM", "SNOW_ICE_FOG", "FLIGHT_DELAY", "PORT_CONGESTION", 
    "VEHICLE_BREAKDOWN", "NATURAL_DISASTER", "POLITICAL_UNREST", 
    "BORDER_DELAY", "DOCUMENTATION_ERROR", "OTHER"
]

STATIC_SCENARIOS = {
    "Flood on NH44 near Krishnagiri": {
        "type": "FLOOD", "location": "Krishnagiri", "lat": 12.5266, 
        "lon": 78.2137, "highway": "NH44", "severity": "HIGH"
    },
    "Strike on NH48 near Vellore": {
        "type": "STRIKE", "location": "Vellore", "lat": 12.9165, 
        "lon": 79.1325, "highway": "NH48", "severity": "MEDIUM"
    }
}
