"""
brain/claude_brain.py

THE BRAIN OF THE AGENT.
Uses Claude API to:
1. Analyze disruption from raw news text
2. Reason about shipment risk
3. Generate transparent explanation
4. Suggest best action with justification
"""

import os
import sys
import json
import requests

sys.path.append(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

CLAUDE_API_URL = "https://api.anthropic.com/v1/messages"
CLAUDE_MODEL   = "claude-sonnet-4-20250514"


def call_claude(system_prompt, user_prompt,
                max_tokens=1000):
    """
    Call Claude API.
    Returns response text.
    """
    headers = {
        "x-api-key": os.getenv("ANTHROPIC_API_KEY", ""),
        "Content-Type":      "application/json",
        "anthropic-version": "2023-06-01"
    }

    payload = {
        "model":      CLAUDE_MODEL,
        "max_tokens": max_tokens,
        "system":     system_prompt,
        "messages": [
            {"role": "user", "content": user_prompt}
        ]
    }

    try:
        resp = requests.post(
            CLAUDE_API_URL,
            headers=headers,
            json=payload,
            timeout=30
        )
        if resp.status_code != 200:
            print(f"Claude API error: {resp.status_code} - {resp.text}")
            return None
        data = resp.json()
        return data["content"][0]["text"]
    except Exception as e:
        print(f"Claude API exception: {e}")
        return None


def analyze_disruption_intelligence(
        news_headlines, city=None):
    """
    BRAIN FUNCTION 1:
    Claude reads raw news headlines and extracts
    disruption with full reasoning.

    Returns structured JSON with explanation.
    """

    system = """You are a logistics disruption 
intelligence analyst for India.

You analyze news headlines and extract disruptions 
that could affect road/rail/sea shipments.

Always respond with ONLY valid JSON, no extra text.
No markdown, no backticks. Pure JSON only.

JSON format:
{
  "disruptions": [
    {
      "type": "FLOOD|ACCIDENT|STRIKE|BRIDGE_COLLAPSE|WILDLIFE|LANDSLIDE|POLITICAL_BLOCK|PORT_CONGESTION|ROAD_BLOCK",
      "location": "city name",
      "severity": "LOW|MEDIUM|HIGH|CRITICAL",
      "confidence": 85,
      "affects_modes": ["TRUCK","TRAIN","SHIP"],
      "radius_km": 40,
      "estimated_duration_hours": 6,
      "reasoning": "Plain English explanation of WHY this is a disruption",
      "evidence": "Specific phrases from news that confirm this",
      "source_headline": "original headline"
    }
  ],
  "analysis_summary": "Overall summary of disruption situation"
}"""

    headlines_text = "\n".join(
        [f"- {h}" for h in news_headlines])
    city_context = (f"Focus on disruptions near "
                    f"{city}." if city else
                    "Cover all India.")

    user = f"""Analyze these news headlines for 
logistics disruptions in India.
{city_context}

Headlines:
{headlines_text}

Extract all disruptions that could delay 
road/rail shipments.
Explain your reasoning clearly."""

    result = call_claude(system, user)
    if not result:
        return None

    try:
        # Clean and parse JSON
        clean = result.strip()
        if clean.startswith("```"):
            clean = clean.split("```")[1]
            if clean.startswith("json"):
                clean = clean[4:]
        return json.loads(clean)
    except json.JSONDecodeError:
        return None


def analyze_shipment_risk(shipment, disruption,
                           distance_km):
    """
    BRAIN FUNCTION 2:
    Claude analyzes ONE shipment against ONE
    disruption and gives transparent reasoning.

    This is what shows in the Transparency page.
    Returns full reasoning chain in plain English.
    """

    system = """You are a logistics risk analyst.
You explain why a shipment is at risk in clear,
transparent steps — like a human expert would.

Always respond ONLY in valid JSON. No markdown.

JSON format:
{
  "risk_score": 78,
  "risk_band": "HIGH",
  "delay_hours": 3.5,
  "new_eta": "21:30",
  "confidence_percent": 87,
  "reasoning_chain": [
    {
      "step": 1,
      "title": "Disruption Confirmed",
      "finding": "What was found",
      "evidence": "Why we believe this",
      "source": "Which source confirmed"
    }
  ],
  "plain_english_summary": "One paragraph a manager can read",
  "urgency_reason": "Why this needs immediate attention",
  "recommended_action": "IMMEDIATE_REROUTE|REROUTE_SUGGESTED|MONITOR|NO_ACTION",
  "action_reason": "Why this specific action"
}"""

    eta_h, eta_m = map(int,
                       shipment["eta"].split(":"))

    user = f"""Analyze this shipment risk:

SHIPMENT:
  ID:          {shipment['id']}
  Route:       {shipment['origin']} → {shipment['destination']}
  Highway:     {shipment['highway']}
  Mode:        {shipment['mode']}
  Cargo:       {shipment['cargo_type']}
  Priority:    {shipment['priority']}
  Driver:      {shipment['driver_name']}
  ETA:         {shipment['eta']}
  Cargo tons:  {shipment.get('cargo_tons', 5)}

DISRUPTION:
  Type:        {disruption['type']}
  Location:    {disruption['location']}
  Severity:    {disruption['severity']}
  Radius:      {disruption['radius_km']} km
  Duration:    {disruption.get('duration_hours', 6)} hrs
  Headline:    {disruption.get('headline', '')}
  Source:      {disruption.get('source', '')}

DISTANCE:
  Shipment route passes {distance_km} km from disruption

QUESTIONS TO ANSWER:
1. How serious is this for this specific shipment?
2. What is the likely delay in hours?
3. Should we reroute immediately or wait?
4. Why exactly is this cargo urgent or not?

Calculate new ETA from original {shipment['eta']} 
adding your estimated delay hours.
Be specific and transparent in your reasoning."""

    result = call_claude(system, user,
                         max_tokens=1200)
    if not result:
        return get_fallback_reasoning(
            shipment, disruption, distance_km)

    try:
        clean = result.strip()
        if clean.startswith("```"):
            clean = clean.split("```")[1]
            if clean.startswith("json"):
                clean = clean[4:]
        return json.loads(clean)
    except json.JSONDecodeError:
        return get_fallback_reasoning(
            shipment, disruption, distance_km)


def generate_reroute_recommendation(
        shipment, disruption, alternate_routes):
    """
    BRAIN FUNCTION 3:
    Claude picks the BEST alternate route
    and explains WHY in plain English.
    """

    system = """You are a logistics routing expert.
Pick the best alternate route and explain why.
Respond ONLY in valid JSON. No markdown.

JSON format:
{
  "best_route_index": 0,
  "recommendation": "Which route and why",
  "trade_offs": "What is sacrificed",
  "driver_instruction": "Clear instruction for driver in 2 sentences",
  "customer_message": "What to tell the customer in 1 sentence",
  "estimated_total_delay": 2.5
}"""

    routes_text = json.dumps(alternate_routes,
                             indent=2)

    user = f"""Shipment {shipment['id']} carrying
{shipment['cargo_type']} (Priority: 
{shipment['priority']}) from 
{shipment['origin']} to {shipment['destination']}
is blocked by {disruption['type']} at
{disruption['location']}.

Available alternate routes:
{routes_text}

Pick the BEST route considering:
- Cargo urgency ({shipment['cargo_type']})
- Time vs distance trade-off
- Driver feasibility"""

    result = call_claude(system, user)
    if not result:
        return {
            "best_route_index": 0,
            "recommendation":
                "Take first available alternate",
            "driver_instruction":
                f"Avoid {disruption['location']}, "
                f"take alternate route.",
            "customer_message":
                "Minor delay expected.",
            "estimated_total_delay": 2.0
        }

    try:
        clean = result.strip()
        if clean.startswith("```"):
            clean = clean.split("```")[1]
            if clean.startswith("json"):
                clean = clean[4:]
        return json.loads(clean)
    except json.JSONDecodeError:
        return {
            "best_route_index": 0,
            "recommendation":
                "Take first alternate route",
            "driver_instruction":
                "Avoid disruption, reroute now.",
            "customer_message":
                "Delay expected, rerouting.",
            "estimated_total_delay": 2.0
        }


def get_fallback_reasoning(shipment, disruption,
                            distance_km):
    """Fallback when Claude API unavailable"""
    sev_delay = {
        "CRITICAL": 8, "HIGH": 4,
        "MEDIUM": 2,   "LOW": 1
    }
    delay = sev_delay.get(
        disruption.get("severity","HIGH"), 3)

    try:
        h, m   = map(int, shipment["eta"].split(":"))
        total  = h*60 + m + int(delay*60)
        new_h  = (total//60) % 24
        new_m  = total % 60
        new_eta = f"{new_h:02d}:{new_m:02d}"
    except Exception:
        new_eta = shipment["eta"]

    cargo_scores = {
        "Pharmaceutical":5,"Medical":5,"Food":4,
        "Electronics":3,"Automobile":2,
        "FMCG":2,"General":1
    }
    cargo_score = cargo_scores.get(
        shipment.get("cargo_type","General"),1)
    risk = min(100, 20 * cargo_score +
               20 * delay)

    return {
        "risk_score":      risk,
        "risk_band":       (
            "CRITICAL" if risk>=80 else
            "HIGH" if risk>=60 else
            "MEDIUM" if risk>=30 else "LOW"),
        "delay_hours":     delay,
        "new_eta":         new_eta,
        "confidence_percent": 70,
        "reasoning_chain": [
            {
                "step": 1,
                "title": "Disruption Detected",
                "finding": (
                    f"{disruption['type']} at "
                    f"{disruption['location']}"),
                "evidence": disruption.get(
                    "headline",""),
                "source": disruption.get(
                    "source","")
            },
            {
                "step": 2,
                "title": "Route Impact",
                "finding": (
                    f"Route passes "
                    f"{distance_km}km from disruption"),
                "evidence": (
                    f"Within radius of "
                    f"{disruption['radius_km']}km"),
                "source": "Route Analysis"
            },
            {
                "step": 3,
                "title": "Cargo Urgency",
                "finding": (
                    f"{shipment['cargo_type']} cargo "
                    f"— criticality {cargo_score}/5"),
                "evidence": (
                    f"Priority: "
                    f"{shipment['priority']}"),
                "source": "Shipment Data"
            }
        ],
        "plain_english_summary": (
            f"Shipment {shipment['id']} carrying "
            f"{shipment['cargo_type']} from "
            f"{shipment['origin']} to "
            f"{shipment['destination']} is at "
            f"{disruption['severity']} risk due to "
            f"{disruption['type']} near "
            f"{disruption['location']}. "
            f"Expected delay: {delay} hours."
        ),
        "urgency_reason": (
            f"Cargo is {shipment['cargo_type']} "
            f"with {shipment['priority']} priority"),
        "recommended_action": (
            "IMMEDIATE_REROUTE" if risk>=80 else
            "REROUTE_SUGGESTED" if risk>=60 else
            "MONITOR"),
        "action_reason": (
            "Based on severity and cargo priority")
    }
