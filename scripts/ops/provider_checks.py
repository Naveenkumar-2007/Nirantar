"""Authenticated GET probes. Optional speech probe uses public synthetic text and may consume credits."""
from __future__ import annotations

import argparse
import json
import os
import re
from datetime import UTC, datetime
from typing import Any

import httpx

from nirantar.channels.whatsapp import VERSION
from nirantar.core.demo import is_demo
from nirantar.core.dotenv import load_dotenv


def run(client: httpx.Client, *, speech: bool = False, live: bool = False) -> dict[str, Any]:
    if is_demo():
        raise ValueError("external checks disabled in demo mode")
    e = os.environ
    now = datetime.now(UTC)
    results: dict[str, Any] = {"checked_at": now.isoformat()}

    def probe(name: str, url: str, field: str, **kwargs: Any) -> None:
        try:
            response = client.get(url, follow_redirects=False, **kwargs)
            result = {"http": response.status_code, "schema_ok": False}
            if response.is_success:
                data = response.json()
                if isinstance(data, dict):
                    result["schema_ok"] = (isinstance(data.get(field), list) if field != "id"
                                           else data.get(field) == e.get("WHATSAPP_PHONE_NUMBER_ID"))
            results[name] = result
        except (httpx.HTTPError, ValueError) as exc:
            results[name] = {"error": type(exc).__name__}

    key = e.get("RAZORPAY_KEY_ID", "")
    mode = "test" if key.startswith("rzp_test_") else "live" if key.startswith("rzp_live_") else "unknown"
    results["razorpay_mode"] = mode
    if (mode == "test" or (mode == "live" and live)) and e.get("RAZORPAY_KEY_SECRET"):
        auth = (key, e["RAZORPAY_KEY_SECRET"])
        probe("razorpay_payments", "https://api.razorpay.com/v1/payments?count=1", "items", auth=auth)
        probe("razorpay_recon", "https://api.razorpay.com/v1/settlements/recon/combined", "items", auth=auth,
              params={"year": now.year, "month": now.month, "count": 1})
    if e.get("GROQ_API_KEY"):
        probe("groq_models", "https://api.groq.com/openai/v1/models", "data",
              headers={"Authorization": "Bearer " + e["GROQ_API_KEY"]})
    phone = e.get("WHATSAPP_PHONE_NUMBER_ID", "")
    if phone.isdigit() and e.get("WHATSAPP_ACCESS_TOKEN"):
        probe("whatsapp_number", f"https://graph.facebook.com/{VERSION}/{phone}?fields=id", "id",
              headers={"Authorization": "Bearer " + e["WHATSAPP_ACCESS_TOKEN"]})
    host = e.get("EXOTEL_SUBDOMAIN", "").removeprefix("https://").strip("/")
    sid = e.get("EXOTEL_ACCOUNT_SID", "")
    if (host in {"api.exotel.com", "api.in.exotel.com"} and re.fullmatch("[a-zA-Z0-9_-]+", sid)
            and e.get("EXOTEL_API_KEY") and e.get("EXOTEL_API_TOKEN")):
        probe("exotel_calls", f"https://{host}/v1/Accounts/{sid}/Calls.json?PageSize=1", "Calls",
              auth=(e["EXOTEL_API_KEY"], e["EXOTEL_API_TOKEN"]))
    if speech and e.get("SARVAM_API_KEY"):
        from nirantar.voice.providers import SarvamSpeech
        from nirantar.voice.turn import intent_of

        provider = SarvamSpeech(client=client)
        for lang, words in [("en", "Please stop calling me."), ("hi", "मुझे कॉल मत करो।"),
                            ("te", "నాకు కాల్ చేయకండి.")]:
            try:
                pcm, latency = provider.tts(words, lang, 8000)
                tr = provider.stt(pcm, 8000, lang)
                results[lang] = {"opt_out": intent_of(tr.text) == "opt_out", "tts_ms": latency, "stt_ms": tr.latency_ms}
            except Exception as exc:
                results[lang] = {"error": type(exc).__name__}
                break
    return results


if __name__ == "__main__":
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--speech", action="store_true")
    parser.add_argument("--live-razorpay-read", action="store_true")
    args = parser.parse_args()
    with httpx.Client(timeout=12, follow_redirects=False) as http:
        print(json.dumps(run(http, speech=args.speech, live=args.live_razorpay_read), indent=2))
