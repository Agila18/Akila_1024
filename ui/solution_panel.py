import streamlit as st
import pandas as pd
from datetime import datetime

def render_solution_panel(decisions, notif_agent):
    """
    Displays the Action Center (Tab 4).
    decisions: list of dicts from DecisionAgent
    notif_agent: NotificationAgent instance
    """
    if not decisions:
        st.info("No AT RISK shipments requiring action at this time.")
        return

    st.markdown("## 🎯 Notification Action Center")
    st.markdown("Send direct alerts to drivers and customers for all identified at-risk shipments.")

    for dec in decisions:
        ship_id = dec.get("id", "Unknown")
        with st.container(border=True):
            st.subheader(f"Shipment: {ship_id}")
            
            col_lhs, col_rhs = st.columns(2)
            
            # --- LEFT: SMS ---
            with col_lhs:
                st.markdown("#### 📱 SMS Alert (Driver)")
                driver_name = dec.get("driver_name", "Driver")
                phone = st.text_input(f"Driver Phone ({driver_name})", dec.get("driver_phone", ""), key=f"phone_{ship_id}")
                
                sms_body = notif_agent.build_sms(
                    ship_id, driver_name,
                    dec.get("final_action", "Alert"),
                    dec.get("total_delay_hours", 0),
                    dec.get("new_eta", ""),
                    dec.get("driver_instruction", "")
                )
                st.code(sms_body, language="text")
                
                if st.button(f"📱 Send Driver SMS", key=f"btn_sms_{ship_id}", type="primary", use_container_width=True):
                    with st.spinner("Sending via Twilio..."):
                        res = notif_agent.send_sms(phone, sms_body, ship_id)
                        st.session_state.notification_log.append(notif_agent.notification_log[-1])
                        
                        if res["mode"] == "LIVE":
                            if res["success"]:
                                st.success(f"✅ SMS Sent — SID: {res.get('sid', 'N/A')}")
                            else:
                                st.error(f"❌ SMS Failed: {res.get('error', 'Unknown Error')}")
                        else:
                            st.warning(f"🟡 DEMO — SMS simulated (set TWILIO keys in .env for real SMS)")

            # --- RIGHT: Email ---
            with col_rhs:
                st.markdown("#### 📧 Email Update (Customer)")
                cust_name = dec.get("customer_name", "Customer")
                email = st.text_input(f"Customer Email ({cust_name})", dec.get("customer_email", ""), key=f"email_{ship_id}")
                
                subject = notif_agent.build_email_subject(ship_id)
                st.caption(f"**Subject:** {subject}")
                
                email_body = notif_agent.build_email_body(
                    cust_name, ship_id,
                    dec.get("customer_message", ""),
                    dec.get("total_delay_hours", 0),
                    dec.get("new_eta", "")
                )
                # Show a truncated preview or just an expander
                with st.expander("Preview Email Body"):
                    st.text(email_body)
                
                if st.button(f"📧 Send Customer Email", key=f"btn_email_{ship_id}", type="primary", use_container_width=True):
                    with st.spinner("Sending via SendGrid..."):
                        res = notif_agent.send_email(email, subject, email_body, ship_id)
                        st.session_state.notification_log.append(notif_agent.notification_log[-1])
                        
                        if res["mode"] == "LIVE":
                            if res["success"]:
                                st.success(f"✅ Email Sent — Status: {res.get('status_code', '202')}")
                            else:
                                st.error(f"❌ Email Failed: {res.get('error', 'Unknown Error')}")
                        else:
                            st.warning(f"🟡 DEMO — Email simulated (set SENDGRID keys in .env for real Email)")

    st.divider()
    
    # --- Notification History ---
    st.subheader("📋 Notification History")
    if not st.session_state.get("notification_log"):
        st.info("No notifications sent in this session.")
    else:
        log_df = pd.DataFrame(st.session_state["notification_log"])
        # Ensure correct column order
        cols = ["Time", "Shipment", "Type", "Recipient", "Status", "Mode", "Detail"]
        log_df = log_df[cols]
        st.dataframe(log_df, use_container_width=True, hide_index=True)
