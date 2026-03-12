"""
agents/decision_agent.py
Generates alternate routes, calculates CO2 deltas, and asks Claude AI 
to select the best path balancing time vs emissions vs risk.
"""
import os
import sys
import json
import math
import requests
from datetime import datetime

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agents.log_collector import log_step
from config import ANTHROPIC_API_KEY, GOOGLE_MAPS_API_KEY, CITY_COORDINATES, VEHICLE_EMISSIONS, AVG_SPEED_KMPH


class DecisionAgent:
    def __init__(self):
        self.name = "DecisionAgent"
        
    def haversine(self, lat1, lon1, lat2, lon2):
        """Returns distance in km between two lat/lon points."""
        R = 6371
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)
        a = (math.sin(dlat / 2)**2 + 
             math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2)**2)
        return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    def _get_google_route_data(self, origin, destination, waypoints=None):
        """Queries Google Distance Matrix API for route km/time."""
        fallback_speed = 60
        fallback_km = 0
        o_coords = CITY_COORDINATES.get(origin)
        d_coords = CITY_COORDINATES.get(destination)
        if o_coords and d_coords:
             fallback_km = self.haversine(o_coords["lat"], o_coords["lng"], d_coords["lat"], d_coords["lng"])
             # Add rough overhead for waypoints geometrically
             if waypoints:
                 fallback_km *= 1.3
                 
        fallback_res = {
            "distance_km": round(fallback_km, 2),
            "duration_hours": round(fallback_km / fallback_speed, 2),
            "source": "Haversine"
        }

        if not GOOGLE_MAPS_API_KEY:
            return fallback_res

        try:
            url = "https://maps.googleapis.com/maps/api/distancematrix/json"
            params = {
                "origins": f"{origin},India",
                "destinations": f"{destination},India",
                "key": GOOGLE_MAPS_API_KEY
            }
            if waypoints:
                params["waypoints"] = "|".join([f"{w},India" for w in waypoints])

            resp = requests.get(url, params=params, timeout=5)
            if resp.status_code == 200:
                data = resp.json()
                if data.get("status") == "OK":
                    element = data["rows"][0]["elements"][0]
                    if element["status"] == "OK":
                        dist_km = element["distance"]["value"] / 1000.0
                        dur_hrs = element["duration"]["value"] / 3600.0
                        return {
                            "distance_km": round(dist_km, 2),
                            "duration_hours": round(dur_hrs, 2),
                            "source": "GoogleMaps"
                        }
            return fallback_res
        except Exception as e:
            log_step(self.name, "GOOGLE_API", "WARN", {"error": str(e)})
            return fallback_res

    def get_alternate_routes(self, shipment, disruption):
        """Builds 2 alternate route options avoiding the disruption location."""
        origin = shipment.get("origin")
        dest = shipment.get("destination")
        disruption_loc = disruption.get("location")
        mode = str(shipment.get("mode", "TRUCK")).lower()
        
        log_step(self.name, "GEN_ROUTES", "START", {"origin": origin, "dest": dest, "avoiding": disruption_loc})
        
        # Original metrics
        original_data = self._get_google_route_data(origin, dest)
        original_km = original_data["distance_km"]
        
        # Simple heuristic generation of via-cities to avoid disruption
        # Since we don't have a full complex routing engine right now,
        # we pick nearest neighbors physically separate from the disruption
        all_cities = list(CITY_COORDINATES.keys())
        potential_vias = [c for c in all_cities if c not in [origin, dest, disruption_loc]]
        
        # Find 2 alternative via cities
        vias = []
        if dest == "Chennai" and origin == "Mumbai":
             vias = [["Pune", "Hyderabad"], ["Surat", "Kolkata"]] # example static overrides
        elif origin == "Chennai" and dest == "Bangalore" and disruption_loc == "Krishnagiri":
             vias = [["Kanchipuram", "Vellore"], ["Pondicherry", "Salem"]]
        else:
            # Fallback random distinct
            vias = [[potential_vias[0]], [potential_vias[1]]]

        options = []
        for i, via in enumerate(vias):
            r_data = self._get_google_route_data(origin, dest, waypoints=via)
            extra_km = r_data["distance_km"] - original_km
            
            feas = "HIGH"
            if extra_km > 100: feas = "MEDIUM"
            if extra_km > 300: feas = "LOW"
            
            co2 = round(r_data["distance_km"] * VEHICLE_EMISSIONS.get(mode, 0.258), 2)
            
            options.append({
                "name": f"Alternate {i+1}",
                "route_id": f"ALT-{i+1}",
                "via": via,
                "total_km": r_data["distance_km"],
                "eta_hours": r_data["duration_hours"],
                "co2_kg": co2,
                "feasibility": feas,
                "extra_km": round(max(0, extra_km), 2)
            })
            
        log_step(self.name, "GEN_ROUTES", "SUCCESS", {"count": len(options)})
        return options, original_data

    def calculate_co2_delta(self, original_km, alternate_km, mode):
        """Calculates exact CO2 emission difference."""
        mode = str(mode).lower()
        factor = VEHICLE_EMISSIONS.get(mode, 0.258)
        
        orig_co2 = round(original_km * factor, 2)
        alt_co2 = round(alternate_km * factor, 2)
        delta = round(alt_co2 - orig_co2, 2)
        pct = round((delta / orig_co2 * 100) if orig_co2 > 0 else 0, 1)
        
        return {
            "original_co2": orig_co2,
            "alternate_co2": alt_co2,
            "delta_co2": delta,
            "delta_percent": pct
        }

    def decide(self, shipment, disruption, risk_analysis, alternate_routes, orig_km):
        """Asks Claude API to select the best route balancing delay vs CO2."""
        log_step(self.name, "CLAUDE_DECISION", "START")
        
        if not ANTHROPIC_API_KEY:
             log_step(self.name, "CLAUDE_DECISION", "CRITICAL", {"error": "Missing ANTHROPIC_API_KEY"})
             return None

        # Build context prompt
        mode = str(shipment.get("mode", "TRUCK")).lower()
        orig_co2 = round(orig_km * VEHICLE_EMISSIONS.get(mode, 0.258), 2)
        
        prompt = f"""You are an expert logistics AI.
Shipment Data:
ID: {shipment.get('id')}
Cargo: {shipment.get('cargo_type')} (Priority: {shipment.get('priority')})
Mode: {mode}

Risk Profile:
{json.dumps(risk_analysis, indent=2)}

Original Route:
Distance: {orig_km} km
CO2 Impact: {orig_co2} kg

Alternate Options:
{json.dumps(alternate_routes, indent=2)}

Task: Pick the absolute best alternate route (if any) considering cargo priority, delay tolerance, and CO2 impact.
Return ONLY JSON:
{{
  "recommended_route": "name or ID of route, or 'ORIGINAL'",
  "reason": "Detailed explanation balancing CO2 constraints + delivery urgency",
  "co2_impact": float (the delta kg of CO2),
  "time_impact": "string (e.g. '+2.5 hrs')",
  "original_co2": float,
  "alternate_co2": float,
  "delta_co2": float,
  "final_action": "IMMEDIATE_REROUTE/MONITOR/DELAY/NO_ACTION",
  "driver_instruction": "string message to driver",
  "customer_message": "string message to customer"
}}
"""
        try:
            resp = requests.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": ANTHROPIC_API_KEY,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json"
                },
                json={
                    "model": "claude-3-5-haiku-20241022",
                    "max_tokens": 1000,
                    "messages": [{"role": "user", "content": prompt}]
                },
                timeout=20
            )

            if resp.status_code == 200:
                resp_data = resp.json()
                content = resp_data["content"][0]["text"].strip()
                
                if content.startswith("```json"): content = content[7:]
                if content.startswith("```"): content = content[3:]
                if content.endswith("```"): content = content[:-3]

                decision = json.loads(content.strip())
                log_step(self.name, "CLAUDE_DECISION", "SUCCESS", {"action": decision.get("final_action")})
                return decision
                
            log_step(self.name, "CLAUDE_DECISION", "ERROR", {"status": resp.status_code, "msg": resp.text})
            return None
        except Exception as e:
            log_step(self.name, "CLAUDE_DECISION", "CRITICAL", {"error": str(e)})
            return None

    def run(self, assessed_shipments):
        """Adapter to maintain UI compatibility in app.py."""
        log_step(self.name, "RUN_START", "INFO", {"count": len(assessed_shipments)})
        decisions = []
        
        for s in assessed_shipments:
            d = s.get("disruption_info", {})
            risk = s.get("risk_analysis", {})
            
            if not d or not risk:
                decisions.append({**s, "final_action": "NO_ACTION"})
                continue
                
            # 1. Generate alternates
            alts, orig_data = self.get_alternate_routes(s, d)
            
            # 2. Add exact CO2 metrics into the AI prompt
            mode = s.get("mode", "TRUCK")
            for alt in alts:
                co2_metrics = self.calculate_co2_delta(orig_data["distance_km"], alt["total_km"], mode)
                alt.update(co2_metrics)
                
            # 3. Consult Claude for final decision
            decision = self.decide(s, d, risk, alts, orig_data["distance_km"])
            
            if decision:
                s_copy = s.copy()
                s_copy["final_action"] = decision.get("final_action", "NO_ACTION")
                s_copy["driver_instruction"] = decision.get("driver_instruction", "No instructions.")
                s_copy["customer_message"] = decision.get("customer_message", "No updates.")
                
                # Format properly for our UI `solution_panel.py` wrapper expectations
                s_copy["reroute_plan"] = {
                    "recommendation": f"Route: {decision.get('recommended_route')} | Impact: {decision.get('time_impact')} | +{decision.get('delta_co2')}kg CO2",
                    "trade_offs": decision.get("reason"),
                    "options": alts
                }
                
                try:
                    # Attempt a rough float parsing for upstream UI
                    if isinstance(decision.get("time_impact"), str):
                         hrs = float(decision["time_impact"].replace("+","").replace("hrs","").split()[0])
                    else:
                         hrs = float(decision.get("time_impact", 0))
                except:
                    hrs = 0.0
                    
                s_copy["total_delay_hours"] = hrs
                s_copy["new_eta"] = f"Delayed (+{hrs}h)"
                s_copy["decided_by"] = "Claude API"
                
                decisions.append(s_copy)
            else:
                decisions.append({**s, "final_action": "NO_ACTION"})

        log_step(self.name, "RUN_FINISH", "SUCCESS", {"processed": len(decisions)})
        return decisions
