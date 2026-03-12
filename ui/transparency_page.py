"""
ui/transparency_page.py — UPGRADED
Shows Claude's full reasoning chain transparently
"""

import streamlit as st
import pandas as pd
import plotly.express as px
from config import DEMO_MODE
from whatif_engine import WhatIfEngine

def render_transparency(shipment):
    """
    THE TRANSPARENCY PAGE.
    Shows exactly HOW and WHY the agent
    made its decision. Step by step.
    """
    if shipment.get("safe"):
        st.success(f"✅ {shipment.get('id', '')} — No disruption affecting this route right now.")
        return

    d_info  = shipment.get("disruption_info", {})
    risk    = shipment.get("risk_score", 0)
    delay   = shipment.get("delay_hours", 0)
    brain   = shipment.get("analyzed_by", "Rule Engine")

    colA, colB = st.columns([5, 1])
    with colA:
        st.markdown("## 🔍 AI Risk Analysis & Reasoning")
    with colB:
        badge_text = "DEMO MODE" if DEMO_MODE else "LIVE API"
        badge_color = "#f39c12" if DEMO_MODE else "#e74c3c"
        st.markdown(
            f"<div style='text-align: right; padding-top: 15px;'>"
            f"<span style='background-color: {badge_color}; color: white; padding: 4px 10px; border-radius: 4px; font-weight: bold; font-size: 14px;'>{badge_text}</span>"
            f"</div>", 
            unsafe_allow_html=True
        )

    # ── TOP METRICS ──
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Risk Score", f"{risk}/100", shipment.get("risk_band",""))
    c2.metric("Predicted Delay", f"{delay} hrs")
    c3.metric("Original ETA", shipment.get("eta",""))
    c4.metric("New ETA", shipment.get("new_eta",""))
    c5.metric("AI Confidence", f"{shipment.get('confidence_percent', 0)}%")

    st.divider()

    # ── PLAIN ENGLISH SUMMARY ──
    summary = shipment.get("plain_english_summary","")
    if summary:
        st.info(f"💬 **Summary:** {summary}")

    urgency = shipment.get("urgency_reason","")
    if urgency:
        st.warning(f"⚡ **Urgency:** {urgency}")

    st.divider()

    # ── DISRUPTION DETAILS + EVIDENCE ──
    col1, col2 = st.columns(2)

    with col1:
        st.markdown("### 🚨 Disruption Detected")
        sev_colors = {
            "CRITICAL": "🔴", "HIGH": "🟠", "MEDIUM": "🟡", "LOW": "🟢"
        }
        sev = d_info.get("disruption_severity","")
        icon = sev_colors.get(sev, "⚪")

        st.markdown(f"**Type:** {d_info.get('disruption_type','')}")
        st.markdown(f"**Location:** {d_info.get('disruption_location','')}")
        st.markdown(f"**Severity:** {icon} {sev}")
        st.markdown(f"**Distance from route:** {d_info.get('distance_km','')} km")
        highway = d_info.get("highways_affected", [])
        st.markdown(f"**Highway:** {', '.join(highway) if highway else 'Unknown'}")
        
    with col2:
        st.markdown("### 📰 Evidence Sources")
        st.markdown(f"**Source:** {d_info.get('source','')}")
        st.info(f"**Headline:** {d_info.get('headline','')}")
        
        pub_date = d_info.get("published_date", "")
        if pub_date:
            st.markdown(f"**Published:** {pub_date}")
            
        url = d_info.get("source_url", "")
        if url:
            st.markdown(f"🔗 [View Source]({url})")

    st.divider()

    # ── STEP BY STEP REASONING CHAIN ──
    st.markdown("### 🧠 AI Reasoning — Step by Step")
    st.caption("No black box. This is exactly how the AI reached its conclusion.")

    chain = shipment.get("reasoning_chain", [])
    if not chain:
        st.info("No detailed reasoning chain available.")
    
    for step in chain:
        step_num = step.get("step", 0)
        title    = step.get("title", f"Step {step_num}")
        finding  = step.get("finding", "")
        evidence = step.get("evidence", "")
        source   = step.get("source", "")

        with st.expander(f"Step {step_num}: {title}", expanded=True):
            st.markdown(f"**Finding:** {finding}")
            if evidence:
                st.markdown(f"**Evidence:** {evidence}")
            if source:
                st.caption(f"Source: {source}")

    st.divider()

    # ── DECISION ──
    st.markdown("### 🎯 Agent Decision")

    action = shipment.get("recommended_action", "PENDING")
    reason = shipment.get("action_reason", "No decision rendered yet.")

    action_styles = {
        "IMMEDIATE_REROUTE": ("🔴", "error"),
        "REROUTE_SUGGESTED": ("🟠", "warning"),
        "MONITOR":           ("🟡", "info"),
        "NO_ACTION":         ("🟢", "success")
    }

    icon, style = action_styles.get(action, ("⚪", "info"))

    if style == "error":
        st.error(f"### {icon} {action}\n\n**Reason:** {reason}")
    elif style == "warning":
        st.warning(f"### {icon} {action}\n\n**Reason:** {reason}")
    elif style == "success":
        st.success(f"### {icon} {action}\n\n**Reason:** {reason}")
    else:
        st.info(f"### {icon} {action}\n\n**Reason:** {reason}")

    # ── ALTERNATE ROUTES & CO2 ──
    orig_co2 = shipment.get("original_co2")
    alt_co2 = shipment.get("alternate_co2")
    
    if orig_co2 is not None and alt_co2 is not None:
        st.markdown("### 🌿 Alternate Routes & CO2 Impact")
        
        c1, c2 = st.columns(2)
        with c1:
            st.markdown(f"**Recommended Route:** {shipment.get('recommended_route', 'N/A')}")
            st.markdown(f"**Time Impact:** {shipment.get('time_impact', 'N/A')}")
            st.markdown(f"**CO2 Impact:** {shipment.get('co2_impact', 'N/A')}")
            
        with c2:
            data = pd.DataFrame({
                "Route": ["Original", "Alternate"],
                "CO2 Emissions (kg)": [orig_co2, alt_co2]
            })
            fig = px.bar(
                data, 
                x="Route", 
                y="CO2 Emissions (kg)",
                color="Route",
                color_discrete_map={"Original": "#3498db", "Alternate": "#2ecc71"},
                title="CO2 Comparison"
            )
            fig.update_layout(height=250, margin=dict(l=20, r=20, t=40, b=20))
            st.plotly_chart(fig, use_container_width=True)

    st.divider()

    # ── WHAT-IF SIMULATOR ──
    with st.expander("⚡ What-If Scenario Simulator", expanded=False):
        engine = WhatIfEngine()
        
        st.markdown("### Test Hypothetical Logistics Scenarios")
        st.caption("Simulate how additional disruptions would dynamically affect this specific shipment using our AI Risk Engine.")
        
        tab_preset, tab_custom = st.tabs(["Preset Conditions", "Custom AI Prompt"])
        
        with tab_preset:
            st.markdown("#### Section A: Standard Conditions")
            
            c_type = st.selectbox("Select Scenario Category", list(engine.CONDITION_PARAMS.keys()))
            params = engine.CONDITION_PARAMS[c_type]
            
            c1, c2 = st.columns(2)
            with c1:
                delay_hrs = st.slider("Duration of Disruption (Hours)", 
                                    min_value=float(params["delay_range"][0]), 
                                    max_value=float(params["delay_range"][1]), 
                                    value=float(params["delay_range"][0]) * 2)
            with c2:
                sev = st.radio("Severity Multiplier", ["LOW", "MEDIUM", "HIGH", "CRITICAL"], horizontal=True, index=2)
                
            st.markdown(f"**Affected Modes:** {', '.join(params['modes'])}")
            
            if st.button("▶ Run Simulation", type="primary", key="btn_sim_preset"):
                with st.spinner("Calculating physical logistics vectors..."):
                    res = engine.simulate(shipment, c_type, delay_hrs, sev)
                    
                    st.success("Simulation Complete!")
                    m1, m2, m3 = st.columns(3)
                    m1.metric("Adjusted Added Delay", f"{res['adjusted_delay']} hrs", delta=f"{res['adjusted_delay']} hrs directly added", delta_color="inverse")
                    m2.metric("New Total Risk Score", f"{res['adjusted_risk']}/100", delta=f"{res['adjusted_risk'] - risk} pts added", delta_color="inverse")
                    m3.metric("New ETA Target", res['new_eta'])
                    
                    st.markdown(f"**Action Recommendation:** {res['recommendation']}")
                    
                    col1, col2 = st.columns(2)
                    with col1:
                        # Risk profile multiplier curve
                        curve_df = pd.DataFrame(res["multiplier_curve"], columns=["Severity Multiplier", "Projected Delay Impact (hrs)"])
                        fig = px.line(curve_df, x="Severity Multiplier", y="Projected Delay Impact (hrs)", markers=True, title="Delay Growth Curve")
                        
                        # Add vertical line for current simulation point
                        current_mult = {"CRITICAL": 1.5, "HIGH": 1.0, "MEDIUM": 0.7, "LOW": 0.4}.get(sev, 1.0)
                        fig.add_vline(x=current_mult, line_dash="dash", line_color="red")
                        fig.update_layout(height=300, margin=dict(l=20, r=20, t=40, b=20))
                        st.plotly_chart(fig, use_container_width=True)
                        
                    with col2:
                        # CO2 visualization (unchanged since just delay)
                        orig_val = shipment.get("original_co2", 1500)
                        co2_df = pd.DataFrame({
                            "Scenario": ["Baseline", "What-If Route"],
                            "CO2 (kg)": [orig_val, orig_val + res["co2_delta"]]
                        })
                        c_fig = px.bar(co2_df, x="Scenario", y="CO2 (kg)", color="Scenario", title="CO2 Impact",
                                      color_discrete_map={"Baseline": "#3498db", "What-If Route": "#e74c3c"})
                        c_fig.update_layout(height=300, margin=dict(l=20, r=20, t=40, b=20))
                        st.plotly_chart(c_fig, use_container_width=True)
                    
        with tab_custom:
            st.markdown("#### Section B: Complex AI Reasoning")
            st.markdown("Ask Claude to map out highly specific black-swan events.")
            
            user_prompt = st.text_area("Describe your own scenario", 
                                       placeholder="e.g. 'What if there is a 6-hour curfew enacted in Chennai tomorrow morning affecting all borders?'")
            
            usr_delay = st.slider("Absolute Impact Limit (Hours)", 0.5, 168.0, 12.0)
            
            if st.button("🤖 Ask Claude", type="primary", key="btn_sim_claude"):
                if not user_prompt:
                    st.error("Please enter a custom scenario first.")
                else:
                    with st.spinner("Claude is analyzing physical constraints..."):
                        res = engine.simulate(shipment, "CUSTOM", usr_delay, "HIGH", user_prompt)
                        
                        st.success("Claude Analysis Complete!")
                        m1, m2, m3 = st.columns(3)
                        m1.metric("Adjusted Added Delay", f"{res['adjusted_delay']} hrs", delta=res['adjusted_delay'], delta_color="inverse")
                        m2.metric("New Total Risk Score", f"{res['adjusted_risk']}/100", delta=res['adjusted_risk'] - risk, delta_color="inverse")
                        m3.metric("New ETA Target", res['new_eta'])
                        
                        st.markdown(f"**Action Recommendation:** {res['recommendation']}")
                        
                        with st.expander("View raw AI Reasoning Chain"):
                            for r_step in res["breakdown_steps"]:
                                st.markdown(f"- {r_step}")
