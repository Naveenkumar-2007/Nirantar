"""Manual research asset. Deliberately separate from scheduled and tenant-partitioned jobs."""
import dagster as dg


@dg.asset(group_name="public_research")
def public_purchase_benchmarks() -> dg.MaterializeResult:  # type: ignore[type-arg]  # Dagster runtime annotation
    from nirantar.ml.public_research import run

    report = run()
    return dg.MaterializeResult(metadata={
        "snapshot": report["snapshot"], "source_class": report["source_class"],
        "eligible_for_production": False, "quarters": report["phonepe"]["quarters"],
        "session_auc": report["session_purchase"]["metrics"]["auc"],
        "repeat_auc": report["repeat_purchase"]["metrics"]["auc"],
    })


@dg.asset(group_name="public_research")
def public_cart_benchmark() -> dg.MaterializeResult:  # type: ignore[type-arg]  # Dagster runtime annotation
    from nirantar.ml.public_cart import run

    report = run()
    return dg.MaterializeResult(metadata={
        "snapshot": report["sha256"], "source_class": report["source_class"],
        "eligible_for_production": False, "test_rows": report["test_rows"],
        "auc": report["metrics"]["auc"], "observed_purchase_rate": report["metrics"]["base_rate"],
    })


defs = dg.Definitions(assets=[public_purchase_benchmarks, public_cart_benchmark])
