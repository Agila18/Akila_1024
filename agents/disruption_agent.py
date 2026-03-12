"""
agents/disruption_agent.py
Step 1 - Tavily News
Step 2 - OpenWeatherMap Geocode + Weather
Step 3 - Claude AI raw text processing
Step 4 - Seed logic / Static Scenarios enrichment
"""
import os
import sys
import json
import requests
from datetime import datetime

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agents.log_collector import log_step
from config import STATIC_SCENARIOS, TAVILY_API_KEY, OPENWEATHER_API_KEY, ANTHROPIC_API_KEY

class DisruptionAgent:
    def __init__(self):
        self.name = "DisruptionAgent"
        
    def detect(self, seed_location=None, seed_type=None):
        self.action_log = []
        log_step(self.name, "START_DETECT", "INFO", {"seed_location": seed_location, "seed_type": seed_type})
        
        # Determine query location
        q_loc = seed_location or "India highway"
        
        # ── Step 1: Tavily Live News Fetch ──
        news_data = []
        news_text = "No news found."
        try:
            log_step(self.name, "STEP_1_TAVILY_NEWS", "START", {"query_location": q_loc})
            if TAVILY_API_KEY:
                t_resp = requests.post(
                    "https://api.tavily.com/search",
                    json={
                        "api_key": TAVILY_API_KEY,
                        "query": f"road disruption accident flood strike {q_loc} today",
                        "search_depth": "advanced",
                        "max_results": 5,
                        "include_answer": True
                    },
                    timeout=10
                )
                if t_resp.status_code == 200:
                    res = t_resp.json()
                    news_data = res.get("results", [])
                    # Combine snippets for Claude
                    snippets = [f"Title: {n.get('title')}\nSnippet: {n.get('content')}\nURL: {n.get('url')}" for n in news_data]
                    news_text = "\n\n".join(snippets)
                    log_step(self.name, "STEP_1_TAVILY_NEWS", "SUCCESS", {"results_count": len(news_data)})
                else:
                    log_step(self.name, "STEP_1_TAVILY_NEWS", "ERROR", {"status_code": t_resp.status_code})
            else:
                log_step(self.name, "STEP_1_TAVILY_NEWS", "SKIP", {"reason": "No API Key"})
                
        except Exception as e:
            log_step(self.name, "STEP_1_TAVILY_NEWS", "CRITICAL", {"error": str(e)})

        # ── Step 2: OpenWeatherMap Fetch ──
        weather_data = {}
        weather_text = "No specific weather data."
        if seed_location and OPENWEATHER_API_KEY:
            try:
                log_step(self.name, "STEP_2_WEATHER_GEOCODE", "START", {"location": seed_location})
                # Geocode
                geo_resp = requests.get(
                    f"https://api.openweathermap.org/geo/1.0/direct?q={seed_location},IN&limit=1&appid={OPENWEATHER_API_KEY}",
                    timeout=5
                )
                if geo_resp.status_code == 200 and geo_resp.json():
                    coords = geo_resp.json()[0]
                    lat, lon = coords["lat"], coords["lon"]
                    log_step(self.name, "STEP_2_WEATHER_GEOCODE", "SUCCESS", {"lat": lat, "lon": lon})
                    
                    # Fetch weather
                    log_step(self.name, "STEP_2_WEATHER_DATA", "START")
                    w_resp = requests.get(
                        f"https://api.openweathermap.org/data/2.5/weather?lat={lat}&lon={lon}&appid={OPENWEATHER_API_KEY}&units=metric",
                        timeout=5
                    )
                    
                    if w_resp.status_code == 200:
                        w_json = w_resp.json()
                        w_cond = w_json.get("weather", [{}])[0]
                        w_main = w_json.get("main", {})
                        w_wind = w_json.get("wind", {})
                        w_rain = w_json.get("rain", {})
                        
                        weather_data = {
                            "main": w_cond.get("main", ""),
                            "description": w_cond.get("description", ""),
                            "temp": w_main.get("temp", ""),
                            "wind_speed": w_wind.get("speed", ""),
                            "visibility": w_json.get("visibility", ""),
                            "rain_1h": w_rain.get("1h", "")
                        }
                        weather_text = (f"Weather at {seed_location} (Lat:{lat}, Lon:{lon}): "
                                        f"{weather_data['main']} - {weather_data['description']}, "
                                        f"Temp: {weather_data['temp']}°C, Wind: {weather_data['wind_speed']}m/s, "
                                        f"Rain 1h: {weather_data['rain_1h']}mm")
                        log_step(self.name, "STEP_2_WEATHER_DATA", "SUCCESS", weather_data)
                    else:
                        log_step(self.name, "STEP_2_WEATHER_DATA", "ERROR", {"status": w_resp.status_code})
                else:
                    log_step(self.name, "STEP_2_WEATHER_GEOCODE", "ERROR", {"status": geo_resp.status_code})
            except Exception as e:
                log_step(self.name, "STEP_2_WEATHER", "CRITICAL", {"error": str(e)})
        elif not OPENWEATHER_API_KEY:
             log_step(self.name, "STEP_2_WEATHER", "SKIP", {"reason": "No API Key"})
             
        # Combine text for Claude
        combined_text = f"--- NEWS ---\n{news_text}\n\n--- WEATHER ---\n{weather_text}"

        # ── Step 3: Pass all raw text to Claude AI ──
        disruptions = []
        try:
            log_step(self.name, "STEP_3_CLAUDE_EXTRACT", "START")
            if ANTHROPIC_API_KEY:
                # Based on prompt requirements
                sys_prompt = "You are a logistics disruption analyst."
                user_prompt = f"""Given this raw news and weather data, extract ALL disruptions. 
Return ONLY JSON array: [{{type, location, lat, lon, highway, severity:HIGH/MEDIUM/LOW, confidence:0-100, headline, source_url, weather_condition, estimated_delay_hours}}]. 
If no disruption found return []. 
Raw data: {combined_text}"""

                c_resp = requests.post(
                    "https://api.anthropic.com/v1/messages",
                    headers={
                        "x-api-key": ANTHROPIC_API_KEY,
                        "anthropic-version": "2023-06-01",
                        "content-type": "application/json"
                    },
                    json={
                        "model": "claude-3-5-haiku-20241022",
                        "max_tokens": 800,
                        "system": sys_prompt,
                        "messages": [{"role": "user", "content": user_prompt}]
                    },
                    timeout=20
                )
                
                if c_resp.status_code == 200:
                    resp_data = c_resp.json()
                    content = resp_data["content"][0]["text"].strip()
                    # Strip markdown block if exists
                    if content.startswith("```json"):
                        content = content[7:]
                    if content.startswith("```"):
                        content = content[3:]
                    if content.endswith("```"):
                        content = content[:-3]
                    
                    try:
                        disruptions = json.loads(content.strip())
                        log_step(self.name, "STEP_3_CLAUDE_EXTRACT", "SUCCESS", {"count": len(disruptions)})
                    except json.JSONDecodeError as e:
                        log_step(self.name, "STEP_3_CLAUDE_EXTRACT", "PARSE_ERROR", {"text": content})
                else:
                    log_step(self.name, "STEP_3_CLAUDE_EXTRACT", "API_ERROR", {"status": c_resp.status_code, "msg": c_resp.text})
            else:
                log_step(self.name, "STEP_3_CLAUDE_EXTRACT", "SKIP", {"reason": "No API Key"})
        except Exception as e:
             log_step(self.name, "STEP_3_CLAUDE_EXTRACT", "CRITICAL", {"error": str(e)})


        # ── Step 4: Seed logic / Static Scenarios enrichment ──
        if seed_location and seed_type:
            # Find the static scenario that matches
            matches = [v for k,v in STATIC_SCENARIOS.items() if v["location"] == seed_location and v["type"] == seed_type]
            
            if matches:
                scenario = matches[0].copy()
                # Check if Claude already found this location
                existing = [d for d in disruptions if str(d.get("location","")).lower() == seed_location.lower()]
                
                if existing:
                    # Enrich existing
                    log_step(self.name, "STEP_4_ENRICH", "MERGING", {"location": seed_location})
                    for ex in existing:
                        ex["weather_condition"] = ex.get("weather_condition", "") or weather_data.get("description", "")
                else:
                    # Inject static scenario enriched with weather
                    log_step(self.name, "STEP_4_ENRICH", "INJECTING", {"location": seed_location})
                    
                    # Estimate delay based on severity
                    sev_delay = {"CRITICAL": 12, "HIGH": 6, "MEDIUM": 3, "LOW": 1}
                    
                    scenario.update({
                        "confidence": 95,
                        "headline": f"Static Scenario: {seed_type} at {seed_location}",
                        "source_url": "System Injection",
                        "weather_condition": weather_data.get("description", "Unknown"),
                        "estimated_delay_hours": sev_delay.get(scenario.get("severity","HIGH"), 4),
                        # Required by downstream modules but might not be in the STATIC mapping yet
                        "radius_km": 30
                    })
                    disruptions.append(scenario)
            else:
                 log_step(self.name, "STEP_4_ENRICH", "SKIP", {"reason": "Seed doesn't match STATIC_SCENARIOS dict"})

        # Final return
        log_step(self.name, "FINISH", "SUCCESS", {"total_disruptions": len(disruptions)})
        return disruptions
    
    def run(self, city=None, shipments=None):
        """Adapter to maintain compatibility with existing app.py calling structure."""
        return self.detect(seed_location=city, seed_type=None)

