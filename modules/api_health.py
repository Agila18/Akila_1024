"""
modules/api_health.py
Module for checking the status and latency of all integrated APIs.
"""
import time
import requests
import concurrent.futures
from datetime import datetime
from config import (
    ANTHROPIC_API_KEY, TAVILY_API_KEY, OPENWEATHER_API_KEY,
    GOOGLE_MAPS_API_KEY, TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN,
    SENDGRID_API_KEY, DEMO_MODE
)

def check_anthropic():
    start = time.time()
    try:
        # Simple list models or similar lightweight check
        # We'll just check if key exists for now or do a dummy call
        if not ANTHROPIC_API_KEY: return {"name": "Anthropic Claude", "status": "❌", "time": 0, "link": "https://console.anthropic.com/"}
        # Real check (lightweight)
        res = requests.get("https://api.anthropic.com/v1/models", headers={"x-api-key": ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01"}, timeout=5)
        latency = int((time.time() - start) * 1000)
        return {"name": "Anthropic Claude", "endpoint": "v1/models", "status": "✅" if res.status_code == 200 else "❌", "time": latency, "link": "https://console.anthropic.com/"}
    except:
        return {"name": "Anthropic Claude", "endpoint": "v1/models", "status": "❌", "time": 0, "link": "https://console.anthropic.com/"}

def check_tavily():
    start = time.time()
    try:
        if not TAVILY_API_KEY: return {"name": "Tavily Search", "endpoint": "v1/search", "status": "❌", "time": 0, "link": "https://tavily.com/"}
        res = requests.post("https://api.tavily.com/search", json={"api_key": TAVILY_API_KEY, "query": "test"}, timeout=5)
        latency = int((time.time() - start) * 1000)
        return {"name": "Tavily Search", "endpoint": "v1/search", "status": "✅" if res.status_code == 200 else "❌", "time": latency, "link": "https://tavily.com/"}
    except:
        return {"name": "Tavily Search", "endpoint": "v1/search", "status": "❌", "time": 0, "link": "https://tavily.com/"}

def check_openweathermap():
    start = time.time()
    try:
        if not OPENWEATHER_API_KEY: return {"name": "OpenWeatherMap", "endpoint": "v2.5/weather", "status": "❌", "time": 0, "link": "https://openweathermap.org/api"}
        res = requests.get(f"https://api.openweathermap.org/data/2.5/weather?q=London&appid={OPENWEATHER_API_KEY}", timeout=5)
        latency = int((time.time() - start) * 1000)
        return {"name": "OpenWeatherMap", "endpoint": "v2.5/weather", "status": "✅" if res.status_code == 200 else "❌", "time": latency, "link": "https://openweathermap.org/api"}
    except:
        return {"name": "OpenWeatherMap", "endpoint": "v2.5/weather", "status": "❌", "time": 0, "link": "https://openweathermap.org/api"}

def check_google_maps():
    start = time.time()
    try:
        if not GOOGLE_MAPS_API_KEY: return {"name": "Google Maps", "endpoint": "distancmatrix/json", "status": "❌", "time": 0, "link": "https://console.cloud.google.com/"}
        res = requests.get(f"https://maps.googleapis.com/maps/api/distancematrix/json?origins=Mumbai&destinations=Delhi&key={GOOGLE_MAPS_API_KEY}", timeout=5)
        latency = int((time.time() - start) * 1000)
        return {"name": "Google Maps", "endpoint": "distancmatrix/json", "status": "✅" if res.status_code == 200 and res.json().get("status") == "OK" else "❌", "time": latency, "link": "https://console.cloud.google.com/"}
    except:
        return {"name": "Google Maps", "endpoint": "distancmatrix/json", "status": "❌", "time": 0, "link": "https://console.cloud.google.com/"}

def check_twilio():
    start = time.time()
    try:
        if not (TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN): return {"name": "Twilio SMS", "endpoint": "v1/Accounts", "status": "❌", "time": 0, "link": "https://www.twilio.com/console"}
        res = requests.get(f"https://api.twilio.com/2010-04-01/Accounts/{TWILIO_ACCOUNT_SID}.json", auth=(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN), timeout=5)
        latency = int((time.time() - start) * 1000)
        return {"name": "Twilio SMS", "endpoint": "v1/Accounts", "status": "✅" if res.status_code == 200 else "❌", "time": latency, "link": "https://www.twilio.com/console"}
    except:
        return {"name": "Twilio SMS", "endpoint": "v1/Accounts", "status": "❌", "time": 0, "link": "https://www.twilio.com/console"}

def check_sendgrid():
    start = time.time()
    try:
        if not SENDGRID_API_KEY: return {"name": "SendGrid Email", "endpoint": "v3/scopes", "status": "❌", "time": 0, "link": "https://app.sendgrid.com/"}
        # Scopes check is a good lightweight way to test key validity
        res = requests.get("https://api.sendgrid.com/v3/scopes", headers={"Authorization": f"Bearer {SENDGRID_API_KEY}"}, timeout=5)
        latency = int((time.time() - start) * 1000)
        return {"name": "SendGrid Email", "endpoint": "v3/scopes", "status": "✅" if res.status_code == 200 else "❌", "time": latency, "link": "https://app.sendgrid.com/"}
    except:
        return {"name": "SendGrid Email", "endpoint": "v3/scopes", "status": "❌", "time": 0, "link": "https://app.sendgrid.com/"}

def check_all_apis():
    """Runs all health checks in parallel."""
    checks = [
        check_anthropic, check_tavily, check_openweathermap,
        check_google_maps, check_twilio, check_sendgrid
    ]
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as executor:
        futures = [executor.submit(check) for check in checks]
        for future in concurrent.futures.as_completed(futures):
            results.append(future.result())
    
    # Add timestamp
    now = datetime.now().strftime("%H:%M:%S")
    for r in results:
        r["last_checked"] = now
        
    return results
