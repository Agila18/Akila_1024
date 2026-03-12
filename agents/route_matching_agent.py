"""
agents/route_matching_agent.py
Step 1 - Generate route coords by interpolating origin to destination via cities
Step 2 - Detect if disruption falls on shipped route (Haversine < 50km)
Step 3 - Calculate ETAs utilizing live Google Maps API (or Haversine fallback)
"""
import os
import sys
import math
import requests
from datetime import datetime

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agents.log_collector import log_step
from config import CITY_COORDINATES, GOOGLE_MAPS_API_KEY, AVG_SPEED_KMPH


class RouteMatchingAgent:
    def __init__(self):
        self.name = "RouteMatchingAgent"

    def haversine(self, lat1, lon1, lat2, lon2):
        """Returns distance in km between two lat/lon points."""
        R = 6371
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)
        a = (math.sin(dlat / 2)**2 + 
             math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2)**2)
        return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    def _interpolate_points(self, lat1, lon1, lat2, lon2, num_points=10):
        """Generates equally spaced points between two coordinates."""
        pts = []
        for i in range(num_points + 1):
            fraction = i / num_points
            lat = lat1 + (lat2 - lat1) * fraction
            lon = lon1 + (lon2 - lon1) * fraction
            pts.append((lat, lon))
        return pts

    def get_route_coords(self, shipment):
        """
        Returns list of (lat, lon) tuples by interpolating 10 points between 
        origin, destination, and all via-cities.
        """
        coords = []
        waypoint_cities = [shipment.get("origin")] + shipment.get("cities_on_route", []) + [shipment.get("destination")]
        # Remove empty and keep order distinct
        waypoint_cities = list(dict.fromkeys(c for c in waypoint_cities if c))

        waypoint_coords = []
        for city in waypoint_cities:
            if city in CITY_COORDINATES:
                waypoint_coords.append((CITY_COORDINATES[city]["lat"], CITY_COORDINATES[city]["lng"]))

        if len(waypoint_coords) < 2:
            return coords

        for i in range(len(waypoint_coords) - 1):
            p1 = waypoint_coords[i]
            p2 = waypoint_coords[i+1]
            seg = self._interpolate_points(p1[0], p1[1], p2[0], p2[1], 10)
            coords.extend(seg if i == 0 else seg[1:]) # Avoid duplicating the joint point
            
        return coords

    def get_google_eta(self, origin, destination, mode="TRUCK", waypoints=None):
        """
        Calculates ETA using Google Maps API.
        Falls back to pure Haversine distance / average speed if API fails or KEY missing.
        """
        origin_coords = CITY_COORDINATES.get(origin)
        dest_coords = CITY_COORDINATES.get(destination)
        
        # Haversine fallback calculation
        hav_km = 0
        if origin_coords and dest_coords:
            hav_km = self.haversine(origin_coords["lat"], origin_coords["lng"], 
                                    dest_coords["lat"], dest_coords["lng"])
        
        speed = AVG_SPEED_KMPH.get(mode.upper(), 60)
        fallback_result = {
            "duration_hours": round(hav_km / speed, 2),
            "distance_km": round(hav_km, 2),
            "source": "Haversine"
        }

        if not GOOGLE_MAPS_API_KEY:
             log_step(self.name, "GOOGLE_ETA", "SKIP", {"reason": "No Google Maps API Key", "fallback_km": hav_km})
             return fallback_result

        try:
            log_step(self.name, "GOOGLE_ETA", "START", {"origin": origin, "dest": destination})
            url = "https://maps.googleapis.com/maps/api/distancematrix/json"
            params = {
                "origins": f"{origin},India",
                "destinations": f"{destination},India",
                "key": GOOGLE_MAPS_API_KEY
            }
            resp = requests.get(url, params=params, timeout=5)
            
            if resp.status_code == 200:
                data = resp.json()
                if data.get("status") == "OK":
                    element = data["rows"][0]["elements"][0]
                    if element["status"] == "OK":
                        dist_km = element["distance"]["value"] / 1000.0  # meters to km
                        dur_hrs = element["duration"]["value"] / 3600.0   # sec to hours
                        
                        res = {
                            "duration_hours": round(dur_hrs, 2),
                            "distance_km": round(dist_km, 2),
                            "source": "GoogleMaps"
                        }
                        log_step(self.name, "GOOGLE_ETA", "SUCCESS", res)
                        return res
                        
            log_step(self.name, "GOOGLE_ETA", "ERROR", {"status": resp.status_code, "data": resp.text[:200]})
            return fallback_result
            
        except Exception as e:
            log_step(self.name, "GOOGLE_ETA", "CRITICAL", {"error": str(e)})
            return fallback_result

    def match(self, shipments, disruptions):
        """
        Calculates min distance from disruption to any point on shipment route coords.
        If min_distance < 50km: mark shipment AT_RISK.
        """
        log_step(self.name, "MATCH_START", "INFO", {"shipments": len(shipments), "disruptions": len(disruptions)})
        results = []

        for d in disruptions:
            d_lat = d.get("lat") or CITY_COORDINATES.get(d.get("location", ""), {}).get("lat")
            d_lon = d.get("lon") or CITY_COORDINATES.get(d.get("location", ""), {}).get("lng")
            
            if not d_lat or not d_lon:
                log_step(self.name, "MATCH_SKIP", "WARN", {"reason": "Disruption missing lat/lon", "disruption": d.get("location")})
                continue

            for s in shipments:
                route_coords = self.get_route_coords(s)
                if not route_coords:
                    continue

                min_distance = float('inf')
                for lat, lon in route_coords:
                    dist = self.haversine(d_lat, d_lon, lat, lon)
                    if dist < min_distance:
                        min_distance = dist

                at_risk = min_distance < 50.0
                
                if at_risk:
                     log_step(self.name, "FOUND_RISK", "WARN", {
                         "shipment": s["id"], "disruption": d.get("location"), "dist_km": round(min_distance, 1)
                     })
                     
                # Original ETA check
                eta_data = self.get_google_eta(s.get("origin"), s.get("destination"), s.get("mode", "TRUCK"))

                results.append({
                    "shipment": s,
                    "disruption": d,
                    "proximity_km": round(min_distance, 2),
                    "original_eta_hours": eta_data["duration_hours"],
                    "eta_source": eta_data["source"],
                    "at_risk": at_risk
                })
        
        # Log final aggregated output
        at_risk_count = sum(1 for r in results if r["at_risk"])
        log_step(self.name, "MATCH_FINISH", "SUCCESS", {"total": len(results), "at_risk": at_risk_count})
        
        return results

    def run(self, shipments, disruptions, selected_city=None):
        """App.py adapter."""
        # Previous hook in app.py expects returning matching arrays of risk/safe.
        # This translates the dict array logic exactly into what the Streamlit app expects
        # so that the UI does not crash.
        raw_matches = self.match(shipments, disruptions)
        
        at_risk_list = []
        safe_list = []
        
        # We need to map `raw_matches` back to shipment dicts containing `disruptions_affecting` keys
        # for app compatibility.
        shipment_risk_map = {}
        for rm in raw_matches:
            sid = rm["shipment"]["id"]
            if rm["at_risk"]:
                if sid not in shipment_risk_map:
                    s_copy = rm["shipment"].copy()
                    s_copy["disruptions_affecting"] = []
                    shipment_risk_map[sid] = s_copy
                
                # Append enriched disruption
                enriched_d = rm["disruption"].copy()
                enriched_d["distance_km"] = rm["proximity_km"]
                enriched_d["original_eta_hours"] = rm["original_eta_hours"]
                enriched_d["eta_source"] = rm["eta_source"]
                
                # App expects specific keys
                enriched_d["disruption_type"] = enriched_d.get("type")
                enriched_d["disruption_location"] = enriched_d.get("location")
                enriched_d["disruption_severity"] = enriched_d.get("severity")
                enriched_d["radius_km"] = enriched_d.get("radius_km", 50)

                shipment_risk_map[sid]["disruptions_affecting"].append(enriched_d)
                
        # Fill lists
        at_risk_list = list(shipment_risk_map.values())
        at_risk_ids = set(shipment_risk_map.keys())
        
        for s in shipments:
            if s["id"] not in at_risk_ids:
                s_copy = s.copy()
                s_copy["safe"] = True
                safe_list.append(s_copy)
                
        return at_risk_list, safe_list
