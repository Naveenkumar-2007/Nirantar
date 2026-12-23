"""Model zoo (M1–M12). Each module: model class, train(), serving contract, model card."""

import os


def training_threads() -> int:
    """Bound CPU use per LightGBM fit when several tenants train on a shared worker."""
    threads = int(os.environ.get("NIRANTAR_ML_THREADS", "2"))
    if threads < 1:
        raise ValueError("NIRANTAR_ML_THREADS must be positive")
    return min(threads, os.cpu_count() or 1)
