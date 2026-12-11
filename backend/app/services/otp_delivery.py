"""Configurable 6-digit OTP delivery (Twilio SMS, MSG91 SMS, SMTP Email).

Never logs OTP codes.
"""

import json
import os
import secrets
import smtplib
import time
import urllib.parse
import urllib.request
from email.message import EmailMessage

OTP_TTL_SECONDS = 600  # 10 minutes
_OTP_STORE: dict[str, dict[str, object]] = {}


def generate_otp_code() -> str:
    return f"{secrets.randbelow(900000) + 100000}"


def _twilio_post(sid: str, token: str, *, to_number: str, from_number: str, body: str) -> bool:
    import base64

    data = urllib.parse.urlencode(
        {"To": to_number, "From": from_number, "Body": body}
    ).encode("utf-8")
    req = urllib.request.Request(
        f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
        data=data,
        method="POST",
    )
    auth = base64.b64encode(f"{sid}:{token}".encode("utf-8")).decode("ascii")
    req.add_header("Authorization", f"Basic {auth}")
    with urllib.request.urlopen(req, timeout=10) as resp:
        return 200 <= resp.status < 300


def _send_via_twilio(phone: str, code: str) -> tuple[bool, bool]:
    """Send OTP via Twilio SMS and/or WhatsApp. Returns (sms_sent, whatsapp_sent)."""
    sid = (os.getenv("TWILIO_ACCOUNT_SID") or "").strip()
    token = (os.getenv("TWILIO_AUTH_TOKEN") or "").strip()
    sms_from = (os.getenv("TWILIO_FROM_NUMBER") or "").strip()
    wa_from = (os.getenv("TWILIO_WHATSAPP_FROM") or "").strip()
    if not (sid and token and (sms_from or wa_from)):
        return False, False

    e164 = phone if phone.startswith("+") else f"+91{phone[-10:]}"
    body = f"Your GIG-Guard verification code is {code}. Valid for 10 minutes."

    sms_sent = False
    if sms_from:
        try:
            sms_sent = _twilio_post(sid, token, to_number=e164, from_number=sms_from, body=body)
        except Exception:
            sms_sent = False

    wa_sent = False
    if wa_from:
        from_wa = wa_from if wa_from.startswith("whatsapp:") else f"whatsapp:{wa_from}"
        to_wa = f"whatsapp:{e164}"
        try:
            wa_sent = _twilio_post(sid, token, to_number=to_wa, from_number=from_wa, body=body)
        except Exception:
            wa_sent = False

    return sms_sent, wa_sent


def _send_via_msg91(phone: str, code: str) -> bool:
    auth_key = (os.getenv("MSG91_AUTH_KEY") or "").strip()
    template_id = (os.getenv("MSG91_TEMPLATE_ID") or "").strip()
    if not (auth_key and template_id):
        return False

    mobile = phone.lstrip("+")
    if len(mobile) == 10:
        mobile = f"91{mobile}"
    payload = json.dumps(
        {
            "template_id": template_id,
            "recipients": [{"mobiles": mobile, "OTP": code}],
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        "https://control.msg91.com/api/v5/flow/",
        data=payload,
        method="POST",
        headers={"authkey": auth_key, "content-type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return 200 <= resp.status < 300


def _send_via_smtp(email: str, code: str) -> bool:
    host = (os.getenv("SMTP_HOST") or "").strip()
    user = (os.getenv("SMTP_USER") or "").strip()
    password = (os.getenv("SMTP_PASS") or "").strip()
    if not (host and user and password and email):
        return False

    port = int(os.getenv("SMTP_PORT", "587"))
    sender = (os.getenv("SMTP_FROM") or user).strip()
    msg = EmailMessage()
    msg["Subject"] = "Your GIG-Guard verification code"
    msg["From"] = sender
    msg["To"] = email
    msg.set_content(f"Your GIG-Guard verification code is {code}. It expires in 10 minutes.")

    with smtplib.SMTP(host, port, timeout=10) as server:
        server.starttls()
        server.login(user, password)
        server.send_message(msg)
    return True


def send_verification_code(
    *,
    user_id: str,
    phone: str,
    email: str | None = None,
) -> dict[str, object]:
    """Generate and deliver a 6-digit verification code.

    Tries Twilio SMS -> MSG91 SMS -> SMTP Email. Returns an error if no provider is configured.
    """
    previous = _OTP_STORE.get(user_id)
    if previous and time.time() - float(previous.get("created_at", 0)) < 60:
        raise ValueError("Please wait before requesting another code.")
    code = generate_otp_code()
    _OTP_STORE[user_id] = {
        "phone": phone,
        "code": code,
        "expires_at": time.time() + OTP_TTL_SECONDS,
        "created_at": time.time(),
        "attempts": 0,
    }

    sms_sent, wa_sent = _send_via_twilio(phone, code)
    if sms_sent or wa_sent:
        channels = " & ".join(
            ch for ch, ok in (("SMS", sms_sent), ("WhatsApp", wa_sent)) if ok
        )
        mode = "sms_whatsapp_twilio" if (sms_sent and wa_sent) else ("whatsapp_twilio" if wa_sent else "sms_twilio")
        return {
            "sent": True,
            "delivery_mode": mode,
            "message": f"We sent a 6-digit code to your phone via {channels}.",
        }
    try:
        msg91_sent = _send_via_msg91(phone, code)
    except Exception:
        msg91_sent = False
    if msg91_sent:
        return {"sent": True, "delivery_mode": "sms_msg91", "message": "We sent a 6-digit code to your phone by SMS."}
    try:
        email_sent = bool(email and _send_via_smtp(email, code))
    except Exception:
        email_sent = False
    if email_sent:
        return {"sent": True, "delivery_mode": "email_smtp", "message": "We sent a 6-digit code to your email."}

    _OTP_STORE.pop(user_id, None)
    raise ValueError(
        "No SMS/Email provider configured. Set TWILIO_ACCOUNT_SID, MSG91_AUTH_KEY, or SMTP_HOST."
    )


def verify_code(*, user_id: str, phone: str, code: str) -> bool:
    """Verify a submitted 6-digit code against the active session."""
    record = _OTP_STORE.get(user_id)
    if record is not None:
        if time.time() > float(record["expires_at"]):
            _OTP_STORE.pop(user_id, None)
            return False
        attempts = int(record.get("attempts", 0))
        if attempts >= 5:
            _OTP_STORE.pop(user_id, None)
            return False
        record["attempts"] = attempts + 1
        if record["phone"] == phone and secrets.compare_digest(str(record["code"]), code):
            _OTP_STORE.pop(user_id, None)
            return True
    return False
