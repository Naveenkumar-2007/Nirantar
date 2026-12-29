"""Restrict the private pilot to read access and authenticated onboarding."""

from fastapi import Request
from fastapi.responses import JSONResponse
from workspace_local import permitted

from nirantar.api.serve import app


@app.middleware("http")
async def restrict_pilot(request: Request, call_next):
    if not permitted(request.method, request.url.path):
        return JSONResponse({"detail": "This operation is disabled in the AWS pilot."}, status_code=403)
    return await call_next(request)
