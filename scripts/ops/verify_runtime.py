"""Compare the running loopback services with this checkout. Never change a running process."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import httpx

from nirantar.core.build import MIGRATION, SOURCE_SHA256


def web_digest() -> str:
    root = Path(__file__).resolve().parents[2] / "apps/web"
    digest = hashlib.sha256()
    files = [root / name for name in ("package.json", "package-lock.json", "next.config.ts", "tsconfig.json")]
    for folder in ("src", "public"):
        files.extend(p for p in (root / folder).rglob("*") if p.is_file() and not p.is_symlink())
    for path in sorted(files):
        digest.update(path.relative_to(root).as_posix().encode() + b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def verify(client: httpx.Client, api: int, worker: int, web: int) -> dict[str, Any]:
    checks: dict[str, Any] = {}
    versions: dict[str, tuple[str, str]] = {}
    for key, port, path in [
        ("api", api, "/version"), ("worker", worker, "/version"), ("ready", api, "/ready"),
        ("services", worker, "/health"), ("watchdog", worker, "/ops/health"), ("web", web, "/welcome"),
        ("web_api", web, "/api/runtime"),
        ("docs", api, "/docs"), ("schema", api, "/openapi.json"),
    ]:
        try:
            response = client.get(f"http://127.0.0.1:{port}{path}", follow_redirects=False)
            status = response.status_code
            result: dict[str, Any] = {"http": status, "ok": status == 200}
            if key == "docs":
                result["ok"] = status == 200 and "swagger-ui" in response.text.lower()
            elif response.is_success and key != "web":
                data = response.json()
                if not isinstance(data, dict):
                    raise ValueError("unexpected response")
                if path == "/version":
                    expected = "nirantar-api" if key == "api" else "nirantar-services"
                    result["service_matches"] = data.get("service") == expected
                    result["source_matches"] = data.get("source_sha256") == SOURCE_SHA256
                    result["migration_matches"] = data.get("migration") == MIGRATION
                    if all(isinstance(data.get(k), str) and data[k].strip() for k in ("build", "environment")):
                        versions[key] = (data["build"], data["environment"])
                    result["ok"] = (status == 200 and result["service_matches"] and result["source_matches"]
                                    and result["migration_matches"] and key in versions)
                if key == "ready":
                    result["ok"] = data.get("ready") is True and data.get("migration") == MIGRATION
                if key == "schema":
                    paths = data.get("paths")
                    result["ok"] = isinstance(paths, dict) and "/v1/finance/payments/{payment_id}/recheck" in paths
                if key == "services":
                    result["ok"] = data.get("status") == "ok"
                if key == "watchdog":
                    result["ok"] = data.get("stale") is False and data.get("pending_alerts") == 0
                if key == "web_api":
                    result["ok"] = ("api" in versions and data.get("build") == versions["api"][0]
                                    and data.get("source") == web_digest() and data.get("api_source") == SOURCE_SHA256)
            checks[key] = {**result, "ok": status == 200 and result["ok"]}
        except (httpx.HTTPError, ValueError) as exc:
            checks[key] = {"ok": False, "error": type(exc).__name__}
    checks["same_build_and_environment"] = {"ok": len(versions) == 2 and versions["api"] == versions["worker"]}
    return {"ok": all(r["ok"] for r in checks.values()), "expected_source_sha256": SOURCE_SHA256,
            "expected_migration": MIGRATION, "checks": checks}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", type=int, default=18080)
    parser.add_argument("--worker", type=int, default=18090)
    parser.add_argument("--web", type=int, default=3010)
    args = parser.parse_args()
    with httpx.Client(timeout=10, trust_env=False) as http:
        report = verify(http, args.api, args.worker, args.web)
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["ok"] else 1)
