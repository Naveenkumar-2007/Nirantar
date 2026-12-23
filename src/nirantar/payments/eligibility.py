"""Shared payment evidence checks for recovery queue, batches and tool calls."""

from sqlalchemy import Connection, text

# Correlated against debit d. Hold even if a linked payment differs in amount
# or customer. Such conflicts need reconciliation before asking for money.
NO_PENDING_OR_PAID = """
    NOT EXISTS (SELECT 1 FROM billing.payments linked
                WHERE linked.tenant_id=d.tenant_id AND linked.debit_id=d.debit_id
                  AND linked.status IS DISTINCT FROM 'failed')
    AND NOT EXISTS (SELECT 1 FROM billing.debit_attempts attempt
                    WHERE attempt.tenant_id=d.tenant_id AND attempt.debit_id=d.debit_id
                      AND attempt.status IN ('charging','captured'))
"""


def payment_clear(conn: Connection, tenant_id: str, debit_id: str, customer_id: str | None = None,
                  *, mandate: bool = False) -> bool:
    return bool(conn.scalar(text(
        "SELECT EXISTS (SELECT 1 FROM billing.debits d "  # noqa: S608 - static predicate only
        "JOIN billing.subscriptions s ON s.tenant_id=d.tenant_id AND s.subscription_id=d.subscription_id "
        "AND s.customer_id=d.customer_id WHERE d.tenant_id=:t AND d.debit_id=:d "
        # The cycle marks a bill attempting before invoking its own collection method.
        "AND (d.status IN ('scheduled','notified','failed') "
        "OR (d.status='attempting' AND s.collection_method=:method)) "
        "AND (CAST(:customer AS text) IS NULL OR d.customer_id=:customer) "
        f"AND {NO_PENDING_OR_PAID})"),
        {"t": tenant_id, "d": debit_id, "customer": customer_id, "method": "mandate" if mandate else "payment_link"}))
