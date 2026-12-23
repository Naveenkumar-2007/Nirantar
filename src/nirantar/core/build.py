"""Capture source identity once per process, including uncommitted backend edits."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path


def source_digest(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        if path.suffix not in {".py", ".yaml", ".html"} or not path.is_file() or path.is_symlink():
            continue
        digest.update(path.relative_to(root).as_posix().encode() + b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


ROOT = Path(__file__).resolve().parents[1]
SOURCE_SHA256 = source_digest(ROOT)
MIGRATION = max(p.name.split("_", 1)[0] for p in (ROOT / "db/migrations/versions").glob("[0-9]*_*.py"))


def identity(service: str) -> dict[str, str]:
    return {"service": service, "build": os.environ.get("NIRANTAR_BUILD_ID", "dev"),
            "environment": os.environ.get("NIRANTAR_ENV", "local"), "migration": MIGRATION,
            "source_sha256": SOURCE_SHA256}
