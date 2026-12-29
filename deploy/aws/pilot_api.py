"""Restrict the private pilot to read access and authenticated onboarding."""

import os

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from workspace_local import permitted

from nirantar.api.serve import app
from nirantar.security.oidc import OIDCVerifier, TokenInvalid

verifier = OIDCVerifier.from_env()


@app.middleware("http")
async def restrict_pilot(request: Request, call_next):
    if request.method == "GET" and request.url.path in {
        "/platform/health", "/platform/tenants", "/platform/dead-letters"
    }:
        subject = os.getenv("PILOT_OPERATOR_SUBJECT")
        auth = request.headers.get("authorization", "")
        if subject and verifier and auth.startswith("Bearer "):
            try:
                claims = await run_in_threadpool(verifier.verify, auth[7:])
            except TokenInvalid:
                claims = {}
            if claims.get("sub") == subject and claims.get("azp") == "nirantar-dashboard":
                # The target route also requires the existing server-to-server platform key.
                return await call_next(request)
        return JSONResponse({"detail": "Operator access required."}, status_code=403)
    if not permitted(request.method, request.url.path):
        return JSONResponse({"detail": "This operation is disabled in the AWS pilot."}, status_code=403)
    return await call_next(request)
