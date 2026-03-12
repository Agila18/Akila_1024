"""
whatif_engine.py
Simulates hypothetical disruptions and calculates their potential
impact on logistics based on predefined parameters or Claude AI.
"""

import os
import sys
import json
import requests
from datetime import datetime

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from agents.log_collector import log_step
from config import ANTHROPIC_API_KEY


class WhatIfEngine:
    def __init__(self):
        self.name = "WhatIfEngine"
        
        # Define base conditions and their heuristic rules
        self.CONDITION_PARAMS = {
            "HEAVY_TRAFFIC":       {"delay_range": (0.5, 4),   "risk_add": 10, "speed_red": 0.4, "modes": ["TRUCK"]},
            "ACCIDENT":            {"delay_range": (1.0, 8),   "risk_add": 20, "speed_red": 0.5, "modes": ["TRUCK"]},
            "ROAD_CLOSURE":        {"delay_range": (2.0, 12),  "risk_add": 35, "speed_red": 1.0, "modes": ["TRUCK"]},
            "RAIN_STORM":          {"delay_range": (0.5, 3),   "risk_add": 15, "speed_red": 0.3, "modes": ["TRUCK", "TRAIN", "SHIP"]},
            "SNOW_ICE_FOG":        {"delay_range": (1.0, 6),   "risk_add": 25, "speed_red": 0.6, "modes": ["TRUCK", "TRAIN", "AIR"]},
            "FLOODING":            {"delay_range": (2.0, 24),  "risk_add": 45, "speed_red": 1.0, "modes": ["TRUCK", "TRAIN"]},
            "FLIGHT_DELAY":        {"delay_range": (1.0, 12),  "risk_add": 15, "speed_red": 1.0, "modes": ["AIR"]},
            "PORT_CONGESTION":     {"delay_range": (2.0, 48),  "risk_add": 25, "speed_red": 1.0, "modes": ["SHIP"]},
            "VEHICLE_BREAKDOWN":   {"delay_range": (1.0, 8),   "risk_add": 30, "speed_red": 1.0, "modes": ["TRUCK", "TRAIN", "SHIP"]},
            "STRIKE":              {"delay_range": (4.0, 72),  "risk_add": 40, "speed_red": 1.0, "modes": ["TRUCK", "TRAIN", "SHIP", "AIR"]},
            "NATURAL_DISASTER":    {"delay_range": (12.0, 168),"risk_add": 60, "speed_red": 1.0, "modes": ["TRUCK", "TRAIN", "SHIP", "AIR"]},
            "POLITICAL_UNREST":    {"delay_range": (2.0, 48),  "risk_add": 35, "speed_red": 1.0, "modes": ["TRUCK", "TRAIN", "SHIP", "AIR"]},
            "BORDER_DELAY":        {"delay_range": (1.0, 24),  "risk_add": 15, "speed_red": 1.0, "modes": ["TRUCK", "TRAIN"]},
            "DOCUMENTATION_ERROR": {"delay_range": (0.5, 6),   "risk_add": 10, "speed_red": 1.0, "modes": ["TRUCK", "TRAIN", "SHIP", "AIR"]},
        }

    def _generate_curve(self, base_delay):
        """Generates a multiplier impact curve for the UI [multiplier, projected_delay]"""
        return [
            [0.5, round(base_delay * 0.5, 1)],
            [1.0, round(base_delay * 1.0, 1)],
            [1.5, round(base_delay * 1.5, 1)],
            [2.0, round(base_delay * 2.0, 1)],
            [3.0, round(base_delay * 3.0, 1)]
        ]

    def _simulate_heuristic(self, shipment, condition_type, delay_hours, severity):
        """Calculates impact using the static CONDITION_PARAMS math."""
        log_step(self.name, "HEURISTIC_SIM", "START", {"type": condition_type, "delay": delay_hours})
        
        params = self.CONDITION_PARAMS.get(condition_type.upper())
        if not params:
            # Fallback for unknown types
             params = {"delay_range": (1, 12), "risk_add": 20, "speed_red": 0.5, "modes": ["TRUCK"]}

        # Adjust based on severity parameter
        sev_mult = {"CRITICAL": 1.5, "HIGH": 1.0, "MEDIUM": 0.7, "LOW": 0.4}.get(severity.upper(), 1.0)
        
        # Calculate impact
        actual_delay = delay_hours * sev_mult
        base_risk = shipment.get("risk_score", 10) # base physical risk
        added_risk = params["risk_add"] * sev_mult
        
        final_risk = min(100, base_risk + added_risk)
        
        # CO2 delta is roughly zero for a delay, unless rerouting happens later
        co2_delta = 0.0
        
        res = {
            "adjusted_delay": round(actual_delay, 1),
            "adjusted_risk": round(final_risk, 1),
            "new_eta": f"+{round(actual_delay, 1)} hrs",
            "co2_delta": co2_delta,
            "recommendation": "REROUTE" if final_risk > 60 else "MONITOR",
            "breakdown_steps": [
                f"Base Risk: {base_risk}",
                f"Condition Multiplier added +{round(added_risk, 1)} Risk Points",
                f"Speed reduction impact calculated at {params['speed_red']*100}%"
            ],
            "multiplier_curve": self._generate_curve(actual_delay)
        }
        log_step(self.name, "HEURISTIC_SIM", "SUCCESS", res)
        return res

    def _simulate_claude(self, shipment, condition_type, user_prompt):
        """Uses Claude AI to intelligently calculate impact if a custom prompt is given."""
        log_step(self.name, "CLAUDE_SIM", "START", {"prompt": user_prompt})
        
        if not ANTHROPIC_API_KEY:
            log_step(self.name, "CLAUDE_SIM", "FAIL", {"reason": "No API Key, falling back"})
            return self._simulate_heuristic(shipment, condition_type, 4.0, "HIGH")

        sys_prompt = "You are a logistics what-if scenario simulator."
        prompt = f"""Given this logistics scenario and user condition: 

User Custom Prompt: "{user_prompt}"
Shipment Mode: {shipment.get('mode', 'TRUCK')}
Cargo: {shipment.get('cargo_type', 'General')}

Calculate the theoretical impact of this exact scenario.
Return ONLY JSON format exactly matching this structure:
{{
    "delay_hours": float,
    "risk_score_delta": int,
    "affected_modes": ["list", "of", "strings"],
    "recommendation": "string (REROUTE/MONITOR/HALT)",
    "breakdown_steps": ["string explanation 1", "string explanation 2"]
}}"""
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
                    "system": sys_prompt,
                    "messages": [{"role": "user", "content": prompt}]
                },
                timeout=15
            )

            if resp.status_code == 200:
                resp_data = resp.json()
                content = resp_data["content"][0]["text"].strip()
                
                if content.startswith("```json"): content = content[7:]
                if content.startswith("```"): content = content[3:]
                if content.endswith("```"): content = content[:-3]

                data = json.loads(content.strip())
                
                delay = data.get("delay_hours", 4.0)
                base_risk = shipment.get("risk_score", 10)
                final_risk = min(100, base_risk + data.get("risk_score_delta", 20))
                
                res = {
                    "adjusted_delay": round(delay, 1),
                    "adjusted_risk": round(final_risk, 1),
                    "new_eta": f"+{round(delay, 1)} hrs",
                    "co2_delta": 0.0,
                    "recommendation": data.get("recommendation", "MONITOR"),
                    "breakdown_steps": data.get("breakdown_steps", ["Claude analyzed custom scenario"]),
                    "multiplier_curve": self._generate_curve(delay)
                }
                log_step(self.name, "CLAUDE_SIM", "SUCCESS", {"risk": final_risk})
                return res
            else:
                log_step(self.name, "CLAUDE_SIM", "API_ERROR", {"status": resp.status_code})
                
        except Exception as e:
            log_step(self.name, "CLAUDE_SIM", "CRITICAL", {"error": str(e)})

        # Fallback
        return self._simulate_heuristic(shipment, condition_type, 4.0, "HIGH")


    def simulate(self, shipment, condition_type, delay_hours, severity, user_prompt=None):
        """
        Main entry point. If user_prompt is provided, queries Claude AI. 
        Else uses the static heuristic formulas from CONDITION_PARAMS.
        """
        log_step(self.name, "SIMULATE", "START", {"type": condition_type, "shipment": shipment.get("id")})
        
        if user_prompt and user_prompt.strip():
            return self._simulate_claude(shipment, condition_type, user_prompt)
        else:
            return self._simulate_heuristic(shipment, condition_type, delay_hours, severity)
