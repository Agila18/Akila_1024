"""
ui/shipment_table.py
Step 2: Displays all shipments for the selected city
with AT RISK / SAFE badges and clickable rows.
"""

import streamlit as st
import pandas as pd
from agents.route_matching_agent import RouteMatchingAgent

def render_shipment_table(shipments_all, selected_city=None):
    disruptions = st.session_state.get("disruptions", [])
    
    # 1. Filter by city
    if selected_city and selected_city != "All Cities":
        filtered = []
        for s in shipments_all:
            if selected_city == s.get("origin") or selected_city == s.get("destination") or selected_city in s.get("cities_on_route", []):
                filtered.append(s)
        st.info(f"ℹ️ {len(filtered)} shipments pass through {selected_city}")
    else:
        filtered = shipments_all
        st.info(f"ℹ️ {len(filtered)} total active shipments")

    # 2. Match natively on load
    rm_agent = RouteMatchingAgent()
    matches = rm_agent.match(filtered, disruptions)

    # Compile the highest threat match
    risk_map = {}
    for m in matches:
        sid = m["shipment"]["id"]
        if m["at_risk"]:
            if sid not in risk_map or m["proximity_km"] < risk_map[sid]["proximity_km"]:
                risk_map[sid] = m

    df_data = []

    # Map previous assessments if they exist
    assessed_list = st.session_state.get("assessed", [])
    assessed_map = {a["id"]: a for a in assessed_list}

    for s in filtered:
        sid = s["id"]
        a_data = assessed_map.get(sid, {})
        
        if sid in risk_map:
            m = risk_map[sid]
            st.markdown(
                f'<div style="border: 2px solid #e74c3c; border-radius: 5px; padding: 15px; margin-bottom: 10px; background-color: rgba(231,76,60,0.05);">',
                unsafe_allow_html=True
            )
            st.markdown(f"### 🚨 AT RISK: {sid}")
            st.markdown(f"**Route:** {s.get('origin', '')} → {s.get('destination', '')} | **Mode:** {s.get('mode', '')}")
            
            dis = m['disruption']
            dis_name = dis.get('headline') or f"{dis.get('type')} near {dis.get('location')}"
            st.error(f"**Affected by:** {dis_name} ({m['proximity_km']} km away)")
            
            # 4 metrics
            c1, c2, c3, c4 = st.columns(4)
            r_score = a_data.get("risk_score", "Pending")
            r_delay = a_data.get("delay_hours", "Pending")
            orig_eta = m["original_eta_hours"]
            new_eta = "Pending" if r_delay == "Pending" else round(orig_eta + float(r_delay), 1)

            c1.metric("Risk Score", r_score)
            c2.metric("Est. Delay", f"{r_delay} hrs" if r_delay != "Pending" else "Pending")
            c3.metric("Original ETA", f"{orig_eta} hrs")
            c4.metric("New ETA", f"{new_eta} hrs" if new_eta != "Pending" else "Pending")
            
            # Button
            if st.button("🔍 Full Analysis", key=f"btn_anaylsis_{sid}"):
                st.session_state["selected_shipment"] = a_data or s
                # Show hint instead of programmatic tab flip for native compat
                st.toast("✅ Target Locked! Proceed to 'Analysis' Tab to view Details.")

            st.markdown("</div>", unsafe_allow_html=True)

            df_data.append({
                "Shipment ID": sid,
                "Status": "AT RISK",
                "Origin": s.get("origin"),
                "Destination": s.get("destination"),
                "Mode": s.get("mode"),
                "Cargo": s.get("cargo_type"),
                "Priority": s.get("priority")
            })
        else:
            # SAFE container
            st.markdown(
                f'<div style="border: 2px solid #2ecc71; border-radius: 5px; padding: 15px; margin-bottom: 10px; background-color: rgba(46,204,113,0.05);">'
                f'<h4><span style="background-color: #2ecc71; color: white; padding: 2px 8px; border-radius: 4px;">✅ SAFE</span>  {sid}</h4>'
                f'<b>Route:</b> {s.get("origin", "")} → {s.get("destination", "")} | <b>Mode:</b> {s.get("mode", "")} | <b>Cargo:</b> {s.get("cargo_type", "")}'
                f'</div>',
                unsafe_allow_html=True
            )
            df_data.append({
                "Shipment ID": sid,
                "Status": "SAFE",
                "Origin": s.get("origin"),
                "Destination": s.get("destination"),
                "Mode": s.get("mode"),
                "Cargo": s.get("cargo_type"),
                "Priority": s.get("priority")
            })

    st.markdown("---")
    st.markdown("### 📊 Shipment Directory")
    if df_data:
        df = pd.DataFrame(df_data)
        
        # Color coding logic for pandas display
        def color_status(val):
            return 'color: #e74c3c; font-weight: bold' if val == "AT RISK" else 'color: #2ecc71; font-weight: bold'
        
        st.dataframe(
            df.style.map(color_status, subset=['Status']),
            column_config={
                "Status": st.column_config.TextColumn("Status", help="Risk Identification"),
                "Shipment ID": st.column_config.TextColumn("ID")
            },
            use_container_width=True,
            hide_index=True
        )

    return st.session_state.get("selected_shipment")

def render_shipment_card(s):
    pass # Render shipment table now fulfills entirely inline.
