"""
app.py
LogiAlert — Main Streamlit App
Full pipeline: City → Disruptions → At-Risk Shipments
→ Claude Risk Analysis → Decision → Notify
"""

import json
import os
import sys
from datetime import datetime
import streamlit as st
import pandas as pd
import concurrent.futures
from streamlit_autorefresh import st_autorefresh

try:
    import config
except ImportError:
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))
    import config

from config import MONITORED_CITIES, CITY_COORDINATES

from agents.disruption_agent     import DisruptionAgent
from agents.route_matching_agent import RouteMatchingAgent
from agents.risk_analysis_agent  import RiskAnalysisAgent
from agents.decision_agent       import DecisionAgent
from agents.notification_agent   import NotificationAgent

from ui.city_selector    import render_city_selector, render_city_stats
from ui.shipment_table   import render_shipment_table, render_shipment_card
from ui.transparency_page import render_transparency
from ui.solution_panel   import render_solution_panel
from ui.map_view         import render_map
from agents.log_collector import get_logs, clear_logs
from modules.api_health   import check_all_apis


# ─────────────────────────────────────────────
#  LOAD DATA
# ─────────────────────────────────────────────
@st.cache_data
def load_shipments():
    path = os.path.join(
        os.path.dirname(__file__),
        "data", "shipments.json")
    with open(path, "r") as f:
        return json.load(f)


# ─────────────────────────────────────────────
#  SIDEBAR
# ─────────────────────────────────────────────
st.sidebar.image(
    "https://img.icons8.com/fluency/96/truck.png",
    width=60)
st.sidebar.title("🚛 LogiAlert")
st.sidebar.markdown(
    "*AI-Powered Logistics Disruption Monitor*")
st.sidebar.divider()

city = render_city_selector()
shipments = load_shipments()
render_city_stats(city, shipments)

st.sidebar.divider()
st.sidebar.markdown("**Pipeline Controls**")
run_pipeline = st.sidebar.button(
    "🔍 Scan for Disruptions",
    type="primary",
    use_container_width=True)

st.sidebar.divider()
if st.sidebar.button("🔄 Refresh Live Data", use_container_width=True):
    st.session_state["initialized"] = False
    st.rerun()

if "last_fetched" in st.session_state:
    st.sidebar.caption(f"Last fetched: {st.session_state['last_fetched']}")


st.sidebar.markdown("---")
st.sidebar.caption(
    "Powered by Claude AI + Tavily + "
    "OpenWeatherMap")


# ─────────────────────────────────────────────
#  MAIN HEADER
# ─────────────────────────────────────────────
st.title("🚛 LogiAlert — AI Logistics Monitor")
st.markdown(
    "Real-time disruption detection, "
    "risk analysis & action recommendation "
    "powered by Claude AI.")
st.divider()


# ─────────────────────────────────────────────
#  TABS
# ─────────────────────────────────────────────
tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "🗺️ Live Map",
    "📦 Shipments",
    "🔍 Analysis",
    "🎯 Actions",
    "🤖 Agent Logs",
    "📡 API Health"
])


# ─────────────────────────────────────────────
#  SESSION STATE INIT
# ─────────────────────────────────────────────
for key in ["disruptions", "at_risk",
            "safe", "assessed",
            "decisions", "selected_shipment",
            "notification_log", "api_health_results", "initialized", "last_fetched"]:
    if key not in st.session_state:
        if key == "initialized":
            st.session_state[key] = False
        elif key == "last_fetched":
            st.session_state[key] = None
        else:
            st.session_state[key] = [] if key not in ["selected_shipment", "api_health_results"] else None



# ─────────────────────────────────────────────
#  PIPELINE
# ─────────────────────────────────────────────
# ─────────────────────────────────────────────
#  INITIALIZATION / LIVE REFRESH
# ─────────────────────────────────────────────
if not st.session_state.get("initialized"):
    with st.spinner("🚀 Initializing Live Intelligence Pipeline..."):
        d_agent = DisruptionAgent()
        
        # Parallel fetch for Krishnagiri and Vellore static seeds
        # This ensures they have real live news + weather enrichment
        seeds = [
            ("Krishnagiri", "FLOOD"),
            ("Vellore", "STRIKE")
        ]
        
        live_disruptions = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            future_to_seed = {executor.submit(d_agent.detect, loc, t): (loc, t) for loc, t in seeds}
            for future in concurrent.futures.as_completed(future_to_seed):
                res = future.result()
                if res:
                    live_disruptions.extend(res)
        
        st.session_state["disruptions"] = live_disruptions
        
        # Match to ALL shipments
        rm_agent = RouteMatchingAgent()
        at_risk, safe = rm_agent.run(shipments, live_disruptions)
        st.session_state["at_risk"] = at_risk
        st.session_state["safe"] = safe
        
        st.session_state["initialized"] = True
        st.session_state["last_fetched"] = datetime.now().strftime("%H:%M:%S")

if run_pipeline:
    with st.spinner(
            "🔍 Scanning for disruptions..."):

        # Step 1: Detect disruptions
        d_agent = DisruptionAgent()
        disrupt = d_agent.run(city=city)
        st.session_state["disruptions"] = disrupt

        # Step 2: Match to shipments
        rm_agent = RouteMatchingAgent()
        at_risk, safe = rm_agent.run(
            shipments, disrupt,
            selected_city=city)
        st.session_state["at_risk"] = at_risk
        st.session_state["safe"]    = safe

        # Step 3: Risk analysis (Claude)
        if at_risk:
            ra_agent  = RiskAnalysisAgent()
            assessed  = ra_agent.run(at_risk)
            st.session_state["assessed"] = assessed

            # Step 4: Decision (Claude)
            dec_agent = DecisionAgent()
            decisions = dec_agent.run(assessed)
            st.session_state["decisions"] = decisions
        else:
            st.session_state["assessed"]  = []
            st.session_state["decisions"] = []

    n_risk = len(st.session_state["at_risk"])
    n_safe = len(st.session_state["safe"])
    if n_risk > 0:
        st.error(
            f"⚠️ {n_risk} shipment(s) AT RISK "
            f"| {n_safe} SAFE")
    else:
        st.success(
            f"✅ All {n_safe} shipments SAFE. "
            f"No disruptions detected.")


# ─────────────────────────────────────────────
#  TAB 1: LIVE MAP
# ─────────────────────────────────────────────
with tab1:
    st_autorefresh(interval=30000, key="map_refresh")
    st.subheader("🗺️ Live Shipment Map")
    st.caption(f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    all_shown = (st.session_state["at_risk"]
                 + st.session_state["safe"])
    if not all_shown:
        all_shown = shipments
        
    at_risk_ids = {
        s["id"]
        for s in st.session_state["at_risk"]}
    render_map(
        all_shown,
        at_risk_ids=at_risk_ids,
        disruptions=st.session_state["disruptions"],
        selected_city=city,
        height=550)

    st.markdown("### 📊 Live KPIs")
    kpi1, kpi2, kpi3, kpi4 = st.columns(4)
    with kpi1:
        st.metric("Total Shipments", len(all_shown))
    with kpi2:
        st.metric("🔴 At Risk", len(at_risk_ids))
    with kpi3:
        st.metric("✅ Safe", len(all_shown) - len(at_risk_ids))
    with kpi4:
        st.metric("⚡ Active Disruptions", len(st.session_state["disruptions"]))

    st.markdown("### 🚨 Live Disruption Ticker")
    if not st.session_state["disruptions"]:
        st.info("No active disruptions detected.")
    for d in st.session_state["disruptions"]:
        headline = d.get('headline', f"{d.get('type')} at {d.get('location')}")
        src = d.get('source_url', '#')
        st.warning(f"**{headline}** — [Source]({src})")


# ─────────────────────────────────────────────
#  TAB 2: SHIPMENTS TABLE
# ─────────────────────────────────────────────
with tab2:
    sel = render_shipment_table(shipments, city)
    if sel:
        st.session_state["selected_shipment"] = sel


# ─────────────────────────────────────────────
#  TAB 3: TRANSPARENCY
# ─────────────────────────────────────────────
with tab3:
    assessed = st.session_state.get(
        "assessed", [])

    if not assessed:
        st.info(
            "Run the pipeline first to see "
            "Claude's reasoning.")
    else:
        ship_ids = [s["id"] for s in assessed]
        choice   = st.selectbox(
            "Select shipment to inspect",
            ship_ids)
        selected = next(
            (s for s in assessed
             if s["id"] == choice), None)
        if selected:
            render_transparency(selected)


# ─────────────────────────────────────────────
#  TAB 4: ACTIONS
# ─────────────────────────────────────────────
with tab4:
    decisions = st.session_state.get("decisions", [])
    if not decisions:
        st.info("Run the pipeline first to see action recommendations.")
    else:
        notif_agent = NotificationAgent()
        render_solution_panel(decisions, notif_agent)


# ─────────────────────────────────────────────
#  TAB 5: AGENT LOGS
# ─────────────────────────────────────────────
with tab5:
    st_autorefresh(interval=3000, key="log_refresh")
    st.subheader("🤖 Live Agent Activity")
    
    col1, col2 = st.columns([1, 1])
    with col1:
        if st.button("🗑️ Clear Logs", use_container_width=True):
            clear_logs()
            st.rerun()
    with col2:
        logs = get_logs()
        if logs:
            df_logs = pd.DataFrame(logs)
            csv = df_logs.to_csv(index=False).encode('utf-8')
            st.download_button(
                "📥 Download CSV",
                csv,
                "agent_activity.csv",
                "text/csv",
                use_container_width=True
            )

    if not logs:
        st.info("No agent activity recorded yet.")
    else:
        # Agent color mapping
        agent_colors = {
            "DisruptionAgent": "blue",
            "RouteMatchingAgent": "purple",
            "RiskAnalysisAgent": "orange",
            "DecisionAgent": "green",
            "NotificationAgent": "teal"
        }
        
        for entry in reversed(logs):
            status = entry.get("status", "INFO").upper()
            role = entry.get("agent", "System")
            color = agent_colors.get(role, "grey")
            
            bg_color = "#2b2b2b"
            if "ALERT" in status or "ERROR" in status: bg_color = "#4a1212"
            if "WARN" in status: bg_color = "#4a4a12"
            if "SUCCESS" in status: bg_color = "#124a12"
            
            st.markdown(
                f"""
                <div style="background-color: {bg_color}; padding: 10px; border-radius: 5px; margin-bottom: 5px; border-left: 5px solid {color};">
                    <span style="color: {color}; font-weight: bold; font-size: 0.8em; border: 1px solid {color}; padding: 2px 5px; border-radius: 3px;">{role}</span>
                    <span style="color: #888; font-size: 0.8em; margin-left: 10px;">{entry.get('timestamp','').split('T')[1][:8]}</span>
                    <p style="margin: 5px 0 0 0;"><b>{entry.get('step','')}</b>: {entry.get('status','')}</p>
                    <p style="font-size: 0.9em; color: #bbb; margin: 2px 0 0 0;">{str(entry.get('details', ''))[:300]}</p>
                </div>
                """,
                unsafe_allow_html=True
            )

# ─────────────────────────────────────────────
#  TAB 6: API HEALTH
# ─────────────────────────────────────────────
with tab6:
    st.subheader("📡 API Infrastructure Health")
    
    c1, c2 = st.columns([2, 1])
    with c1:
        if st.button("🔄 Check All APIs Now", type="primary", use_container_width=True):
            with st.spinner("Pinging global infrastructure..."):
                st.session_state["api_health_results"] = check_all_apis()
    
    with c2:
        # Demo mode toggle logic
        import config
        curr_demo = st.toggle("DEMO MODE", value=config.DEMO_MODE, help="If OFF, real APIs will be called.")
        if curr_demo != config.DEMO_MODE:
            # Note: This won't perfectly persist to the OS env in this specific way without more work
            # but for the UI session we can warn.
            st.warning("🔄 Refreshing app state...")
            # Ideally update .env or a session flag here
            
    if not st.session_state["api_health_results"]:
        st.info("Click the button above to test API connectivity.")
    else:
        results = st.session_state["api_health_results"]
        live_count = sum(1 for r in results if r["status"] == "✅")
        st.write(f"### Score: {live_count}/6 APIs Live")
        
        # Grid layout
        rows = [st.columns(3), st.columns(3)]
        for i, res in enumerate(results):
            col = rows[i // 3][i % 3]
            with col:
                st.markdown(
                    f"""
                    <div style="border: 1px solid #444; padding: 15px; border-radius: 10px; background-color: #1e1e1e; height: 180px;">
                        <div style="display: flex; justify-content: space-between;">
                            <span style="font-weight: bold; font-size: 1.1em;">{res['name']}</span>
                            <span style="font-size: 1.2em;">{res['status']}</span>
                        </div>
                        <p style="color: #666; font-size: 0.75em; margin: 2px 0;">Endpoint: <code>{res['endpoint']}</code></p>
                        <p style="color: #888; font-size: 0.8em; margin: 10px 0;">Last check: {res['last_checked']}</p>
                        <p style="font-size: 0.9em;">Latency: <span style="color: #4CAF50;">{res['time']}ms</span></p>
                        <hr style="border: 0.5px solid #333; margin: 10px 0;">
                        <a href="{res['link']}" target="_blank" style="color: #3498db; text-decoration: none; font-size: 0.8em;">Get API Key ↗</a>
                    </div>
                    """,
                    unsafe_allow_html=True
                )
    
    import config
    if not config.DEMO_MODE:
        st.warning("⚠️ **PROD WARNING**: You are currently in LIVE mode. Real APIs will be called and real credits will be used for SMS/Email notifications.")
