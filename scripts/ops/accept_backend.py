"""Repeatable, offline-provider recovery acceptance. Do not use as a live release gate."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from nirantar.core.build import MIGRATION, ROOT, SOURCE_SHA256, source_digest

REPO = Path(__file__).resolve().parents[2]
SUITES = {
    "e2e": "acceptance_999 recovery_batch business_loop checkout_recovery mandate_health mandate_retry "
           "payment_health provider_retries receivables revival_loop always_on_services mcp_server a2a_server",
    "integration": "api bank_statement_api setu_control failure_history copilot rag",
    "unit": "financial_proof setu bank_matching",
}
EXCLUDED = ["test_copilot_eval_gates_with_a_live_model", "test_live_grounded_answer"]
OPT_IN = {
    "tests/integration/test_copilot.py": {EXCLUDED[0]},
    "tests/integration/test_rag.py": {EXCLUDED[1]},
    "tests/unit/test_agents.py": {"test_live_telugu_draft_via_sarvam"},
    "tests/unit/test_llm_gateway.py": {"test_live_groq_structured_output"},
    "tests/soak/test_services_soak.py": {"test_services_soak"},
    "tests/sandbox/test_razorpay_sandbox.py": {
        "test_list_payments_authenticates_and_maps", "test_create_payment_link_is_idempotent_on_reference",
        "test_unknown_payment_is_a_clean_rejection", "test_backfill_source_reads_history_and_reports_disabled_products",
    },
}
BATCH_FIELDS = {"dispatches"} | {
    f"{arm}_{field}" for arm in ("treatment", "holdout")
    for field in ("customers", "recovered", "eligible_minor", "retained_minor", "settled_minor")
}


def summarize(xml: Path) -> dict[str, object]:
    """Export aggregate evidence only. JUnit messages, parameters and logs can contain secrets."""
    totals = dict(passed=0, skipped=0, failed=0, errors=0)
    suites: dict[str, dict[str, int]] = {}
    batch: dict[str, int] = {}
    unexpected_skips = 0
    for case in ElementTree.parse(xml).iter("testcase"):  # noqa: S314 - own temporary pytest output
        module = case.get("file", "").replace(chr(92), "/")
        if not module.startswith("tests/") or not module.endswith(".py") or ".." in module:
            raise ValueError("Unexpected test module")
        counts = suites.setdefault(module, dict.fromkeys(totals, 0))
        status = next((key for tag, key in (("error", "errors"), ("failure", "failed"), ("skipped", "skipped"))
                       if case.find(tag) is not None), "passed")
        counts[status] += 1
        totals[status] += 1
        if status == "skipped" and case.get("name") not in OPT_IN.get(module, set()):
            unexpected_skips += 1
        if (module == "tests/e2e/test_recovery_batch.py" and status == "passed"
                and case.get("name") == "test_batch_recovers_verified_money_against_a_holdout"):
            for prop in case.iter("property"):
                key = prop.attrib["name"]
                if key not in BATCH_FIELDS or key in batch:
                    raise ValueError("Unexpected or duplicate batch property")
                batch[key] = int(prop.attrib["value"])
    if batch.keys() != BATCH_FIELDS or any(v < 0 for v in batch.values()):
        raise ValueError("Missing or invalid recovery batch evidence")
    return dict(**totals, unexpected_skips=unexpected_skips, suites=suites,
                batch=dict(currency="INR", bank_confirmed_minor=None, **batch))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true", help="Collect all tests and report opt-in skips separately")
    full = parser.parse_args().full
    local = REPO / ".local"
    local.mkdir(exist_ok=True)
    target = REPO / "evals/results" / ("backend_full_acceptance.json" if full else "backend_acceptance.json")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.unlink(missing_ok=True)
    env = {k: v for k, v in os.environ.items() if k.upper() in {
        "PATH", "HOME", "USERPROFILE", "TEMP", "TMP", "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT",
        "LOCALAPPDATA", "APPDATA", "HOMEDRIVE", "HOMEPATH", "LANG", "TMPDIR",
    }}
    env.update(NIRANTAR_NO_DOTENV="1", NIRANTAR_REQUIRE_SERVICES="1", NIRANTAR_BACKEND_ACCEPTANCE="1",
               OMP_NUM_THREADS="2", OPENBLAS_NUM_THREADS="1", PYTHONUTF8="1")
    files = [f"tests/{folder}/test_{name}.py" for folder, names in SUITES.items() for name in names.split()]
    selection = ["tests"] if full else [*files, "-k", "not (" + " or ".join(EXCLUDED) + ")"]
    with TemporaryDirectory(dir=local) as folder:
        xml = Path(folder) / "result.xml"
        env["MLFLOW_TRACKING_URI"] = f"sqlite:///{(Path(folder) / 'registry.db').as_posix()}"
        result = subprocess.run([sys.executable, "-m", "pytest", *selection, "-o", "addopts=",  # noqa: S603
                                 "-o", "junit_family=legacy", "--strict-markers", "--tb=short", "-v",
                                 f"--junitxml={xml}"], cwd=REPO, env=env)
        if result.returncode:
            return result.returncode
        summary = summarize(xml)
    suites = summary["suites"]
    assert isinstance(suites, dict)
    if not all(suites.get(f, {}).get("passed") for f in files) or SOURCE_SHA256 != source_digest(ROOT):
        raise SystemExit("Missing suite, incomplete batch evidence or source changed during run")
    git = shutil.which("git")
    if not git:
        raise SystemExit("Git is required to identify the tested revision")
    revision = subprocess.check_output([git, "rev-parse", "HEAD"], cwd=REPO, text=True).strip()  # noqa: S603
    report = dict(scope="Controlled fixtures only. No live providers, merchant revenue or uplift.",
                  timestamp=datetime.now(UTC).isoformat(), source_sha256=SOURCE_SHA256, migration=MIGRATION,
                  revision=revision, excluded_live_tests=[] if full else EXCLUDED, **summary)
    if not full:
        report["suites"] = {Path(path).stem: counts["passed"] for path, counts in suites.items()}
    if summary["failed"] or summary["errors"] or summary["unexpected_skips"] or (not full and summary["skipped"]):
        return 1
    report["status"] = "PARTIAL" if summary["skipped"] else "PASS"
    target.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(target)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
