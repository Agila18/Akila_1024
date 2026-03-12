"""
agents/risk_analysis_agent.py
Passes matched shipment and disruption data to Claude AI
to generate a transparent, step-by-step risk assessment.
"""
import os
import sys
import json
import requests
from datetime import datetime

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agents.log_collector import log_step
from config import ANTHROPIC_API_KEY


class RiskAnalysisAgent:
    def __init__(self):
        self.name = "RiskAnalysisAgent"

    def analyze(self, shipment, disruption, proximity_km, weather_data=None):
        """
        Sends shipment context and disruption to Claude Haiku to retrieve
        a transparent 6-step JSON risk reasoning map.
        """
        log_step(self.name, "ANALYZE_START", "INFO", {
            "shipment": shipment.get("id"),
            "disruption": disruption.get("type"),
            "proximity_km": proximity_km
        })

        if not ANTHROPIC_API_KEY:
             log_step(self.name, "ANALYZE", "CRITICAL", {"error": "Missing ANTHROPIC_API_KEY"})
             return None

        # Format context for Claude
        cx = {
            "shipment": shipment,
            "disruption": disruption,
            "proximity_km": proximity_km,
            "weather": weather_data or "Unknown"
        }
        
        sys_prompt = "You are a logistics risk analyst. Produce a transparent step-by-step risk assessment."
        user_prompt = f"""Given this context, analyze the risk.
Return ONLY JSON: 
{{
  "steps": [
    {{"step": 1, "title": "Disruption Detected", "finding": "...", "evidence": "...", "source": "..."}},
    {{"step": 2, "title": "News Source Verified", "finding": "...", "evidence": "...", "source": "..."}},
    {{"step": 3, "title": "Route Proximity", "finding": "Route passes Xkm from disruption", "evidence": "...", "source": "Route Analysis"}},
    {{"step": 4, "title": "Cargo Criticality", "finding": "CARGO_TYPE — criticality X/5", "evidence": "...", "source": "Shipment DB"}},
    {{"step": 5, "title": "Delay Estimation", "finding": "X hours delay", "evidence": "Based on disruption type + severity + weather", "source": "Prediction Model"}},
    {{"step": 6, "title": "Risk Score", "finding": "XX/100 — CRITICAL/HIGH/MEDIUM/LOW", "evidence": "Severity×Proximity×Cargo×Weather formula", "source": "Risk Engine"}}
  ],
  "risk_score": 85,
  "delay_hours": 4.5,
  "confidence": 92,
  "decision": "IMMEDIATE_REROUTE/MONITOR/DELAY/NO_ACTION",
  "decision_reason": "...",
  "summary": "one sentence",
  "urgency_note": "..."
}}

Context:
{json.dumps(cx, indent=2)}
"""

        try:
            log_step(self.name, "CLAUDE_CALL", "START")
            resp = requests.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": ANTHROPIC_API_KEY,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json"
                },
                json={
                    # Using haiku as requested
                    "model": "claude-3-5-haiku-20241022",
                    "max_tokens": 1500,
                    "system": sys_prompt,
                    "messages": [{"role": "user", "content": user_prompt}]
                },
                timeout=20
            )

            if resp.status_code == 200:
                resp_data = resp.json()
                content = resp_data["content"][0]["text"].strip()
                
                if content.startswith("```json"):
                    content = content[7:]
                if content.startswith("```"):
                    content = content[3:]
                if content.endswith("```"):
                    content = content[:-3]

                analysis = json.loads(content.strip())
                analysis["mode"] = "LIVE"
                
                # Derive Risk Band for compatibility
                score = analysis.get("risk_score", 0)
                band = "LOW"
                if score >= 80: band = "CRITICAL"
                elif score >= 60: band = "HIGH"
                elif score >= 40: band = "MEDIUM"
                analysis["risk_band"] = band

                log_step(self.name, "CLAUDE_CALL", "SUCCESS", {"risk_score": score, "decision": analysis.get("decision")})
                return analysis

            log_step(self.name, "CLAUDE_CALL", "ERROR", {"status": resp.status_code, "msg": resp.text})
            return None

        except json.JSONDecodeError as e:
            log_step(self.name, "CLAUDE_CALL", "PARSE_ERROR", {"error": str(e), "text": content})
            return None
        except Exception as e:
            log_step(self.name, "CLAUDE_CALL", "CRITICAL", {"error": str(e)})
            return None

    def run(self, at_risk_shipments):
        """
        Adapter for app.py. Accepts the mapped `at_risk_list` returned
        by RouteMatchingAgent, and loops them against Claude.
        """
        log_step(self.name, "RUN_START", "INFO", {"count": len(at_risk_shipments)})
        assessed_list = []

        for s in at_risk_shipments:
            # Reconstruct the highest priority disruption
            disruptions = s.get("disruptions_affecting", [])
            if not disruptions:
                continue
                
            # Default to largest radius one or first
            d = disruptions[0]
            
            # The previous module stored `distance_km` as the proximity
            prox = d.get("distance_km", 50)
            
            # App expects weather separately but we have it inside the disruption (weather_condition)
            w_data = d.get("weather_condition", "Clear conditions")

            analysis = self.analyze(s, d, prox, w_data)
            
            if analysis:
                s_copy = s.copy()
                s_copy["risk_analysis"] = analysis
                s_copy["risk_score"] = analysis.get("risk_score")
                s_copy["risk_band"] = analysis.get("risk_band")
                s_copy["delay_hours"] = analysis.get("delay_hours")
                
                # App expects specific transparency fields at the root
                s_copy["analyzed_by"] = "Claude API"
                s_copy["reasoning_chain"] = []
                
                # Port the steps over into the string list `transparency_page.py` expects
                for step in analysis.get("steps", []):
                    # Combine finding + evidence
                    chain_str = f"**{step['title']}**: {step['finding']} (Src: {step['source']})"
                    s_copy["reasoning_chain"].append(chain_str)
                    
                s_copy["disruption_info"] = d
                s_copy["recommended_action"] = analysis.get("decision")
                
                assessed_list.append(s_copy)
            else:
                # If Claude fails, just pass it forward without enrichment to avoid crashing
                assessed_list.append(s)

        log_step(self.name, "RUN_FINISH", "SUCCESS", {"assessed": len(assessed_list)})
        return assessed_list
