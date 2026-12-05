# Aadhaar Card Verification — How It Works

## Current Setup (Prototype)

GIG-Guard uses a **local, self-contained prototype** for Aadhaar verification. No external identity verification service, SMS gateway, or government API is integrated.

### What we use

| Component | What it does | Service |
|-----------|-------------|---------|
| **Aadhaar number validation** | Verhoeff checksum algorithm validates the 12-digit Aadhaar number format and check digit | Local code in `backend/app/services/identity.py` (`is_valid_aadhaar_verhoeff`) |
| **OTP delivery** | A 6-digit code is generated and stored in memory | In-memory dict `_AADHAAR_OTPS` in `backend/app/routers/profile.py` |
| **OTP "sending"** | The code is written to server logs (simulating an SMS gateway) | Python `logging` module — check console output when running the backend |
| **OTP verification** | User submits the code; prototype accepts `123456` or the generated code | In-memory comparison in `verify_aadhaar_v2` endpoint |
| **Data storage** | Only the last 4 digits of Aadhaar are stored (`aadhaar_last4`), never the full number | SQLite `workers.aadhaar_last4` column + `private_storage/` for selfies/proofs |

### Endpoints

- `POST /profile/aadhaar/verify` — First call sends the OTP (logged to console, returns `demo_otp: "123456"`). Second call with the OTP verifies it.
- `POST /profile/phone/send` — Sends a 6-digit phone OTP (logged to console, returns `demo_code`).
- `POST /profile/phone/verify` — Verifies the phone OTP.

### What is NOT implemented

- No real SMS gateway (Twilio, MSG91, AWS SNS, etc.)
- No integration with UIDAI Aadhaar e-KYC or Auth API
- No real telecom provider OTP delivery
- No biometric or fingerprint verification
- No encrypted vault for sensitive identity data

### To add a real Aadhaar verification service

You would need to integrate with one of the following:

1. **UIDAI Aadhaar Authentication API** (government of India) — requires entity registration, API key, and compliance with UIDAI guidelines
2. **Identity verification providers**: Onfido, Jumio, Veriff, Signzy (India-specific), Deepvue, or AuthBridge
3. **SMS gateway**: Twilio, MSG91, AWS SNS, or MessageBird for delivering OTPs

Example flow with a real provider:
```
Frontend: User enters Aadhaar → Backend calls UIDAI/provider → OTP sent to user's phone → Backend verifies OTP with provider → Store only last4 + verification result
```

### Security notes for prototype

- Full Aadhaar numbers are **never** stored or logged
- OTP codes are logged to console for prototype visibility — remove this in production
- OTP store is in-memory (lost on server restart) — use Redis or database in production
- Aadhaar OTP is hardcoded to `123456` in the prototype — replace with random code + real delivery
