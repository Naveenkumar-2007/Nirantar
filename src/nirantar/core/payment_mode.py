"""Payment environment shared by account selection and webhook verification."""

import os


def payment_mode() -> str:
    return "live" if os.environ.get("NIRANTAR_ENV") == "production" else "test"
