"""Pinned public research inputs. No merchant credentials, ingestion queues or database writes."""
from __future__ import annotations

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import sleep

import httpx

RAW = Path("data/raw/public_research")
PULSE = "1239e9fa2c930c9a985c8bc9ab7d68da23e0b71c"
SNAPSHOT = "b2eaf76f5bf54b1d5fffaffba9b9339aad31fba0430a9d77268f957aeaa71209"
UCI = {
    "uci-502.zip": ("502/online+retail+ii.zip", "572e36277c2390fbfde10664750731e0a86f55e33470d91919085f0408e67bfb"),
    "uci-468.zip": ("468/online+shoppers+purchasing+intention+dataset.zip",
                    "2972e6184d3ad7beaaa831d9fc2b059dc3ee29df69d1ec593c466a5cd8485d14"),
}
QUARTERS = [(year, q) for year in range(2018, 2027) for q in range(1, 5) if (year, q) <= (2026, 3)]


def sources() -> dict[str, str]:
    files = {name: "https://archive.ics.uci.edu/static/public/" + pair[0] for name, pair in UCI.items()}
    base = f"https://raw.githubusercontent.com/PhonePe/pulse/{PULSE}/"
    files["pulse-LICENSE"] = base + "LICENSE"
    for year, quarter in QUARTERS:
        for kind in ("merchant", "transaction"):
            files[f"{kind}-{year}-{quarter}.json"] = (
                f"{base}data/aggregated/{kind}/country/india/{year}/{quarter}.json")
    return files


def verify(name: str, data: bytes) -> str:
    digest = hashlib.sha256(data).hexdigest()
    if name in UCI and digest != UCI[name][1]:
        raise ValueError(f"unexpected UCI archive for {name}")
    return digest


def manifest() -> dict[str, dict[str, str]]:
    urls = sources()
    hashes = {k: verify(k, (RAW / k).read_bytes()) for k in urls}
    if hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest() != SNAPSHOT:
        raise ValueError("public research snapshot mismatch")
    return {k: {"url": urls[k], "sha256": hashes[k]} for k in urls}


def fetch() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=120, follow_redirects=True) as client:
        def download(item: tuple[str, str]) -> None:
            name, url = item
            path = RAW / name
            if path.exists():
                verify(name, path.read_bytes())
                return
            for attempt in range(3):
                try:
                    response = client.get(url).raise_for_status()
                    break
                except httpx.HTTPError as exc:
                    if attempt == 2 or (isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code < 500):
                        raise
                    sleep(2 ** attempt)
            verify(name, response.content)
            temp = path.with_suffix(".part")
            temp.write_bytes(response.content)
            temp.replace(path)

        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(download, sources().items()))
