"""Working with a provider that retries on its own (ADR-0031), so Nirantar never makes a customer pay twice.

Razorpay Subscriptions retry a failed charge by themselves — on the charge day and on each of the next three days —
and then move the subscription to `halted` (docs: Subscriptions → Payment Retries, Subscription States). While that
is happening a Nirantar payment link would race the provider's own retry: the customer could pay the link AND be
charged by the retry. So for provider-run subscriptions:

  * `retry_window_end` says until when the provider is still retrying a debit; payment links are refused until then
    (or until the provider reports `halted`, which ends its retries early);
  * `apply_subscription_status` records halted / active / cancelled from the provider's webhook and returns the open
    debits whose recovery can now proceed;
  * `book_overpayment` handles the case that must never be silently kept: a second verified capture for a debit that
    is already paid. The money is booked as owed to the customer and a case is opened for a refund decision.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from nirantar.core.money import Money
from nirantar.db.stores import SqlLedgerStore
from nirantar.ledger import Account, AccountType, Ledger
from nirantar.ledger.ledger import Line
from nirantar.payments.domain import ProviderPayment, ProviderRejected
from nirantar.payments.eligibility import payment_clear
from nirantar.verifier.payments import clearing_account, ensure_accounts

PROVIDER_RETRY_DAYS = 3                       # Razorpay: the charge day + the next three days
OVERPAYMENTS = "liability:overpayments"       # money received twice for one debit: owed back to the customer
STOPPED = ("halted", "cancelled", "paused", "completed")


class ProviderStillRetrying(ValueError):
    pass


def retry_deadline(first_failure: datetime) -> datetime:
    """Include half a day for the final provider event to arrive."""
    return first_failure + timedelta(days=PROVIDER_RETRY_DAYS, hours=12)


def retry_window_end(conn: Connection, tenant_id: str, debit_id: str) -> datetime | None:
    """When the provider stops retrying this debit, or None if it is not retrying (not provider-run, the
    subscription is halted/cancelled, or the window has passed — callers compare with now)."""
    row = conn.execute(text(
        "SELECT s.collection_method, s.status, (SELECT min(coalesce(p.provider_created_at, p.created_at)) FROM "
        "billing.payments p WHERE p.tenant_id=d.tenant_id AND p.debit_id=d.debit_id AND p.status='failed') AS "
        "first_failure FROM billing.debits d JOIN billing.subscriptions s ON s.tenant_id=d.tenant_id AND "
        "s.subscription_id=d.subscription_id WHERE d.tenant_id=:t AND d.debit_id=:d"),
        {"t": tenant_id, "d": debit_id}).one_or_none()
    if row is None or row.collection_method != "provider_subscription" or row.status in STOPPED:
        return None
    if row.first_failure is None:
        return None
    first: datetime = row.first_failure
    return retry_deadline(first)


def assert_not_racing_provider(conn: Connection, tenant_id: str, debit_id: str, now: datetime) -> None:
    if not payment_clear(conn, tenant_id, debit_id):
        raise ValueError("payment evidence or debit status requires review before collection")
    end = retry_window_end(conn, tenant_id, debit_id)
    if end is not None and now < end:
        raise ProviderStillRetrying(
            f"the payment provider is still retrying this charge until {end:%d %b %H:%M} UTC; a payment link now "
            "could charge the customer twice")


def apply_subscription_status(conn: Connection, tenant_id: str, provider: str, provider_subscription_id: str,
                              status: str, now: datetime) -> dict[str, Any] | None:
    """Record the provider's subscription status. Returns the subscription and its open debits, or None if unknown."""
    row = conn.execute(text(
        "UPDATE billing.subscriptions SET status=:s, updated_at=:n WHERE tenant_id=:t AND provider=:p AND "
        "provider_subscription_id=:ps RETURNING subscription_id, customer_id"),
        {"s": status, "n": now, "t": tenant_id, "p": provider, "ps": provider_subscription_id}).first()
    if row is None:
        return None
    debits = [r.debit_id for r in conn.execute(text(
        "SELECT debit_id FROM billing.debits WHERE tenant_id=:t AND subscription_id=:s AND status NOT IN "
        "('succeeded','cancelled')"), {"t": tenant_id, "s": row.subscription_id})]
    return {"subscription_id": row.subscription_id, "customer_id": row.customer_id, "status": status,
            "open_debits": debits}


def book_overpayment(conn: Connection, tenant_id: str, debit_id: str, first_payment_id: str | None,
                     p: ProviderPayment, now: datetime) -> str:
    """A verified capture for a debit that was already paid: DR clearing / CR overpayments (owed to the customer),
    once per provider payment, and a case for a person to refund it. Returns the case id."""
    store = SqlLedgerStore(conn)
    ledger = Ledger(store)
    ensure_accounts(ledger, store, tenant_id, p.provider)
    if store.get_account(tenant_id, OVERPAYMENTS) is None:
        ledger.open_account(Account(tenant_id, OVERPAYMENTS, AccountType.LIABILITY))
    ledger.post(tenant_id=tenant_id, idempotency_key=f"overpaid:{p.provider}:{p.provider_payment_id}",
                memo=f"second payment for already-paid {debit_id}: owed to the customer", effective_at=now,
                provider_ref=p.provider_payment_id,
                lines=[Line(clearing_account(p.provider), debit=p.amount), Line(OVERPAYMENTS, credit=p.amount)])
    case_id = f"cas_ovp_{p.provider_payment_id}"[:64]
    customer: str = conn.execute(text("SELECT customer_id FROM billing.debits WHERE tenant_id=:t AND debit_id=:d"),
                            {"t": tenant_id, "d": debit_id}).scalar_one()
    conn.execute(text(
        "INSERT INTO ops.cases (tenant_id, case_id, kind, subject_id, customer_id, status, summary, opened_at) "
        "VALUES (:t, :c, 'overpayment', :s, :cu, 'escalated', CAST(:sum AS jsonb), :n) ON CONFLICT DO NOTHING"),
        {"t": tenant_id, "c": case_id, "s": debit_id, "cu": customer, "n": now,
         "sum": json.dumps({"debit_id": debit_id, "first_payment_id": first_payment_id,
                            "duplicate_payment_id": p.provider_payment_id, "provider": p.provider,
                            "amount_minor": p.amount.minor, "currency": p.amount.currency,
                            "reason": "the customer paid twice for one charge; refund the duplicate"})})
    return case_id


def refund_overpayment(conn: Connection, tenant_id: str, case_id: str, provider: Any, actor: str,
                       now: datetime) -> dict[str, Any]:
    """Refund the duplicate payment of an overpayment case (idempotent at the provider and in the ledger)."""
    case = conn.execute(text("SELECT status, summary FROM ops.cases WHERE tenant_id=:t AND case_id=:c AND "
                             "kind='overpayment' FOR UPDATE"), {"t": tenant_id, "c": case_id}).one_or_none()
    if case is None:
        raise LookupError("no such overpayment case")
    s = case.summary if isinstance(case.summary, dict) else json.loads(case.summary)
    if case.status == "closed":
        return {"status": "already_refunded", "refund_id": s.get("refund_id")}
    amount = Money(int(s["amount_minor"]), s.get("currency", "INR"))
    if provider.name != s["provider"]:
        raise ProviderRejected("overpayment account mismatch")
    previous = s.get("refund_id")
    if previous:
        refund = provider.fetch_refund(previous)
    else:
        refund = provider.create_refund(s["duplicate_payment_id"], amount,
                                        f"refund-overpaid-{s['duplicate_payment_id']}")
    if (not refund.refund_id or (previous and previous != refund.refund_id)
            or refund.provider != provider.name or refund.provider_payment_id != s["duplicate_payment_id"]
            or (refund.amount.minor, refund.amount.currency) != (amount.minor, amount.currency)):
        raise ProviderRejected("refund identity mismatch")
    if refund.status != "processed":
        state = "pending" if refund.status == "pending" else "needs_review"
        conn.execute(text("UPDATE ops.cases SET summary=summary || CAST(:patch AS jsonb) "
                          "WHERE tenant_id=:t AND case_id=:c"),
                     {"patch": json.dumps({"refund_id": refund.refund_id, "refund_state": state}),
                      "t": tenant_id, "c": case_id})
        return {"status": state, "refund_id": refund.refund_id, "amount_minor": amount.minor}
    store = SqlLedgerStore(conn)
    Ledger(store).post(tenant_id=tenant_id, idempotency_key=f"refund-overpaid:{s['duplicate_payment_id']}",
                       memo=f"refund of duplicate payment for {s['debit_id']} by {actor}", effective_at=now,
                       provider_ref=refund.refund_id,
                       lines=[Line(OVERPAYMENTS, debit=amount), Line(clearing_account(s["provider"]), credit=amount)])
    conn.execute(text("UPDATE ops.cases SET status='closed', closed_at=:n, summary = summary || CAST(:x AS jsonb) "
                      "WHERE tenant_id=:t AND case_id=:c"),
                 {"n": now, "x": json.dumps({"refund_id": refund.refund_id, "refunded_by": actor,
                                              "refund_state": "processed"}), "t": tenant_id,
                  "c": case_id})
    return {"status": "refunded", "refund_id": refund.refund_id, "amount_minor": amount.minor}
