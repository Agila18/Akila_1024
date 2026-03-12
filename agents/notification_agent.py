"""
agents/notification_agent.py
Sends SMS to drivers (via Twilio) and email updates to customers (via SendGrid).
Supports a unified notification log for the UI.
"""

import os
import sys
from datetime import datetime
from twilio.rest import Client
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import (
    TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_FROM_NUMBER,
    SENDGRID_API_KEY, SENDGRID_FROM_EMAIL, DEMO_MODE
)

class NotificationAgent:
    def __init__(self):
        self.name = "NotificationAgent"
        self.notification_log = [] # Unified log for the UI

    def log_event(self, n_type, recipient, shipment_id, status, mode, detail=""):
        entry = {
            "Time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "Shipment": shipment_id,
            "Type": n_type,
            "Recipient": recipient,
            "Status": status,
            "Mode": mode,
            "Detail": detail
        }
        self.notification_log.append(entry)
        return entry

    def build_sms(self, shipment_id, driver_name, action, delay, new_eta, instructions):
        """Constructs a concise SMS body."""
        return (
            f"LogiAlert: Shipment {shipment_id} ALERT. "
            f"Action: {action}. New ETA: {new_eta} (+{delay}h). "
            f"Note: {instructions}. Stay safe."
        )

    def build_email_subject(self, shipment_id):
        return f"Urgent Update: Shipment {shipment_id} - LogiAlert"

    def build_email_body(self, cust_name, ship_id, msg, delay, new_eta):
        return (
            f"Dear {cust_name},\n\n"
            f"This is an automated update regarding Shipment {ship_id}.\n\n"
            f"{msg}\n\n"
            f"Impact Summary:\n"
            f"- Additional Delay: {delay} hours\n"
            f"- Adjusted ETA: {new_eta}\n\n"
            f"Our team is actively monitoring the situation to minimize further impact.\n"
            f"Thank you for your patience.\n\n"
            f"LogiAlert Logistics Operations"
        )

    def send_sms(self, to_phone, body, shipment_id="Unknown"):
        """Sends SMS via Twilio or simulates in DEMO mode."""
        mode = "DEMO" if DEMO_MODE else "LIVE"
        
        if DEMO_MODE or not all([TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_FROM_NUMBER]):
            detail = "Simulated (No creds or DEMO)"
            self.log_event("SMS", to_phone, shipment_id, "SUCCESS (SIM)", mode, detail)
            return {"success": True, "mode": "DEMO", "detail": detail}

        try:
            client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
            message = client.messages.create(
                body=body,
                from_=TWILIO_FROM_NUMBER,
                to=to_phone
            )
            self.log_event("SMS", to_phone, shipment_id, "SUCCESS", "LIVE", f"SID: {message.sid}")
            return {"success": True, "mode": "LIVE", "sid": message.sid}
        except Exception as e:
            self.log_event("SMS", to_phone, shipment_id, "ERROR", "LIVE", str(e))
            return {"success": False, "mode": "LIVE", "error": str(e)}

    def send_email(self, to_email, subject, body, shipment_id="Unknown"):
        """Sends Email via SendGrid or simulates in DEMO mode."""
        mode = "DEMO" if DEMO_MODE else "LIVE"

        if DEMO_MODE or not all([SENDGRID_API_KEY, SENDGRID_FROM_EMAIL]):
            detail = "Simulated (No creds or DEMO)"
            self.log_event("Email", to_email, shipment_id, "SUCCESS (SIM)", mode, detail)
            return {"success": True, "mode": "DEMO", "detail": detail}

        try:
            message = Mail(
                from_email=SENDGRID_FROM_EMAIL,
                to_emails=to_email,
                subject=subject,
                plain_text_content=body
            )
            sg = SendGridAPIClient(SENDGRID_API_KEY)
            response = sg.send(message)
            self.log_event("Email", to_email, shipment_id, "SUCCESS", "LIVE", f"Status: {response.status_code}")
            return {"success": True, "mode": "LIVE", "status_code": response.status_code}
        except Exception as e:
            self.log_event("Email", to_email, shipment_id, "ERROR", "LIVE", str(e))
            return {"success": False, "mode": "LIVE", "error": str(e)}

    # Legacy Compatibility methods (if needed, but we will mostly use individual send_x now)
    def notify_driver(self, shipment, decision):
        ship_id = shipment.get("id", "Unknown")
        name = shipment.get("driver_name", "Driver")
        phone = shipment.get("driver_phone", "")
        body = self.build_sms(
            ship_id, name, 
            decision.get("final_action", "Alert"),
            decision.get("total_delay_hours", 0),
            decision.get("new_eta", ""),
            decision.get("driver_instruction", "")
        )
        res = self.send_sms(phone, body, ship_id)
        return res["success"], body

    def notify_customer(self, shipment, decision):
        ship_id = shipment.get("id", "Unknown")
        name = shipment.get("customer_name", "Customer")
        email = shipment.get("customer_email", "")
        subject = self.build_email_subject(ship_id)
        body = self.build_email_body(
            name, ship_id,
            decision.get("customer_message", ""),
            decision.get("total_delay_hours", 0),
            decision.get("new_eta", "")
        )
        res = self.send_email(email, subject, body, ship_id)
        return res["success"], body
