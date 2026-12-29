"""Package only the public export, then extract the exact candidate for smoke tests."""

import hashlib
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ALLOWED = {".js", ".css", ".html", ".txt", ".webp", ".woff2"}
REQUIRED = {"index.html", "welcome/index.html", "welcome/demo/index.html", "welcome/access/index.html"}


def package(build: Path) -> None:
    site = build / "bundle" / "site"
    archive = build / "site.zip"
    if site.is_symlink() or not site.is_dir() or (build / "candidate").exists():
        raise ValueError("Expected a fresh static export")
    with ZipFile(archive, "x", ZIP_DEFLATED) as output:
        for path in sorted(site.rglob("*")):
            key = path.relative_to(site).as_posix()
            if path.is_symlink() or path.resolve().is_relative_to(site.resolve()) is False:
                raise ValueError("Linked output")
            if path.is_dir():
                continue
            if path.suffix not in ALLOWED or not key.startswith(("_next/", "welcome/", "_not-found/", "404/")) and "/" in key:
                raise ValueError(f"Unexpected output {key}")
            info = ZipInfo(key)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            output.writestr(info, path.read_bytes(), compress_type=ZIP_DEFLATED)
    with ZipFile(archive) as bundle:
        if not REQUIRED.issubset(bundle.namelist()) or bundle.testzip():
            raise ValueError("Missing or corrupt page")
        bundle.extractall(build / "candidate")
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    (build / "site.sha256").write_text(f"{digest}  site.zip\n", encoding="ascii")
    print(digest)


if __name__ == "__main__":
    package(Path(sys.argv[1]))