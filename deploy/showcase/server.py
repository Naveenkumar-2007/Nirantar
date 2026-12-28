"""Disposable public calculator. Only enumerated examples, never merchant input or provider IO."""
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from nirantar.policy.engine import ActionRequest, TenantPolicyConfig, evaluate

app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
root = Path(__file__).resolve().parent
attempts: deque[float] = deque()
amounts = (249900, 499900, 3000000, 450000, 129900, 185000, 99900, 249900)


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.url.path.startswith("/api/"):
        now = time.monotonic()
        while attempts and attempts[0] < now - 60:
            attempts.popleft()
        if len(attempts) >= 1200:
            return JSONResponse({"error": "busy"}, status_code=429)
        attempts.append(now)
        if len(request.url.query) > 200 or request.method != "GET":
            return JSONResponse({"error": "invalid request"}, status_code=400)
    if request.url.path.startswith("/welcome") and "." not in request.url.path and not request.url.path.endswith("/"):
        request.scope["path"] += "/"
    response = await call_next(request)
    response.headers.update({"Referrer-Policy": "no-referrer", "X-Content-Type-Options": "nosniff",
                             "Permissions-Policy": "camera=(), microphone=(), payment=()",
                             "Content-Security-Policy": "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; form-action 'none'; base-uri 'none'"})
    return response


@app.get("/api/replay")
def replay(case: int = Query(ge=0, le=7), advanced: bool = False, cap: int = Query(ge=0, le=3),
           check: Literal["eligible","opted-out","paid","cancelled","duplicate","disputed","no-consent"]="eligible",
           stage: Literal["inspect","approve","capture","settle","refund","dispute"]="inspect"):
    # Replay fixed fictional evidence. This function cannot initiate any financial or communication operation.
    result = evaluate(ActionRequest(
        tenant_id="sample", action_kind="send_whatsapp", segment="b2b" if case == 2 else "subscription",
        now_utc=datetime(2026,12,28,7,0,tzinfo=timezone.utc), purpose="recovery",
        consents={"whatsapp": check != "no-consent"}, contacts_last_7d=1, amount_minor=amounts[case],
        opted_out_channels=frozenset({"whatsapp"}) if check == "opted-out" else frozenset(),
    ), TenantPolicyConfig(max_contacts_7d=cap))
    hold = {3:"MANDATE_EXPIRED",6:"CANCELLED",7:"CAPTURED"}.get(case)
    if not hold and check != "eligible":
        hold = check.upper()
    if not hold and not result.allowed:
        hold = "POLICY_DENIED"
    if not hold and not advanced:
        hold = {0:"NATIVE_RETRY",4:"UNKNOWN",5:"INCIDENT"}.get(case)
    if hold and stage != "inspect" and not (case == 7 and stage in ("refund","dispute")):
        raise HTTPException(409, "Example is blocked")
    captured = case == 7 or stage in ("capture","settle","refund","dispute")
    return {"demo":True,"reason":hold or "REVIEW","policy":result.outcome.value,
            "rules":[h.policy_id for h in result.hits],"stage":stage,
            "amount_minor":amounts[case],"captured_minor":amounts[case] if captured else 0,
            "settled":stage=="settle","bank_matched":False,"currency":"INR"}


@app.get("/ready")
@app.get("/version")
def version():
    return {"ready":True,"demo":True,"merchant":False,"admin":False,"outbound":False,
            "revision":(root/"revision").read_text().strip()}


@app.get("/")
def home():
    return RedirectResponse("/welcome/")


if (root/"site").is_dir():
    app.mount("/", StaticFiles(directory=root/"site",html=True))
