"""Emergency email alert logic with optional Gmail/SMTP delivery."""

import logging
import os
import smtplib
from datetime import datetime, timezone
from email.mime.text import MIMEText

logger = logging.getLogger(__name__)

ALERT_EMAIL_TO = os.environ.get("ALERT_EMAIL_TO", "")
ALERT_EMAIL_FROM = os.environ.get("ALERT_EMAIL_FROM", os.environ.get("SMTP_USER", ""))
SMTP_ENABLED = os.environ.get("SMTP_ENABLED", "false").lower() == "true"


def prepare_alert_payload(user_message, risk_score, conversation_id=None):
    """Build alert payload for storage or email dispatch."""
    return {
        "conversation_id": conversation_id,
        "risk_score": risk_score,
        "user_message_preview": (user_message or "")[:200],
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "recipient": ALERT_EMAIL_TO,
        "subject": "[URGENT] MindCare AI - High Risk Alert",
    }


def send_emergency_alert(user_message, risk_score, conversation_id=None):
    """Send or log an emergency alert."""
    payload = prepare_alert_payload(user_message, risk_score, conversation_id)

    if not SMTP_ENABLED:
        logger.critical(
            "EMERGENCY ALERT (email disabled): risk=%.2f id=%s msg=%s",
            risk_score,
            conversation_id,
            payload["user_message_preview"],
        )
        return {"sent": False, "logged": True, "payload": payload}

    try:
        return _send_smtp_email(payload)
    except Exception as exc:
        logger.error("Failed to send alert email: %s", exc)
        return {"sent": False, "logged": True, "error": str(exc), "payload": payload}


def _send_smtp_email(payload):
    """Send an alert through SMTP (Gmail uses smtp.gmail.com port 587)."""
    smtp_host = os.environ.get("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.environ.get("SMTP_PORT", "587"))
    smtp_user = os.environ.get("SMTP_USER", "").strip()
    smtp_pass = os.environ.get("SMTP_PASS", "").strip()
    smtp_timeout = int(os.environ.get("SMTP_TIMEOUT", "15"))
    recipient = os.environ.get("ALERT_EMAIL_TO", "").strip()

    if not smtp_user or not smtp_pass:
        raise RuntimeError("SMTP_USER and SMTP_PASS must be configured")
    if not recipient:
        raise RuntimeError("ALERT_EMAIL_TO must be configured")

    sender = os.environ.get("ALERT_EMAIL_FROM", smtp_user).strip()
    body = (
        "High-risk conversation detected.\n\n"
        f"Risk Score: {payload['risk_score']}\n"
        f"Time: {payload['timestamp']}\n"
        f"Conversation ID: {payload['conversation_id']}\n\n"
        f"Message preview:\n{payload['user_message_preview']}\n\n"
        "Please review the dashboard and follow your crisis-response procedure immediately."
    )

    msg = MIMEText(body, "plain", "utf-8")
    msg["Subject"] = payload["subject"]
    msg["From"] = sender
    msg["To"] = recipient

    with smtplib.SMTP(smtp_host, smtp_port, timeout=smtp_timeout) as server:
        server.ehlo()
        server.starttls()
        server.ehlo()
        server.login(smtp_user, smtp_pass)
        server.sendmail(sender, [recipient], msg.as_string())

    logger.info("Emergency alert email sent to %s", recipient)
    return {"sent": True, "payload": payload}
