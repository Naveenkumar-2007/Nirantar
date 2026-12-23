"""Call records, call tokens and call outcomes (P11, ADR-0026).

token   tenant . call_id . keyed hash — the only thing an outbound call carries; the gateway resolves everything else
context business name, amount due, language, customer first name — read server-side for the call's debit
outcome what the caller said (OTP-redacted, then encrypted), the intent, and its effect:
          promise_to_pay → an ops.promises row with the extracted date
          link_requested → explicit request, subject to separate messaging checks
          hardship       → an escalated case for a person
          opt_out        → voice consent withdrawn (opted_out += voice)
"""

from __future__ import annotations

import hmac
import json
from datetime import datetime
from typing import Any

from sqlalchemy import Engine, text

from nirantar.core import crypto
from nirantar.core.crypto import lookup_hash
from nirantar.core.ids import new_id
from nirantar.db.session import tenant_tx


class CallTokenError(ValueError):
    pass


def token_for(tenant_id: str, call_id: str) -> str:
    return f"{tenant_id}.{call_id}.{lookup_hash(f'voice-call:{call_id}', tenant_id)[:32]}"


def parse_token(token: str) -> tuple[str, str]:
    parts = (token or "").split(".")
    if len(parts) != 3 or not parts[0].startswith("ten_") or not parts[1].startswith("call_"):
        raise CallTokenError("invalid call token")
    if not hmac.compare_digest(lookup_hash(f"voice-call:{parts[1]}", parts[0])[:32], parts[2]):
        raise CallTokenError("invalid call token")
    return parts[0], parts[1]


def create(engine: Engine, tenant_id: str, customer_id: str, debit_id: str | None, language: str,
           now: datetime, provider: str = "exotel") -> str:
    """`provider='browser'`: a local softphone call — no telephony network will report its end, so the stream does."""
    call_id = new_id("call")
    with tenant_tx(tenant_id, engine) as c:
        c.execute(text("INSERT INTO comms.calls (tenant_id, call_id, provider, debit_id, customer_id, language, "
                       "status, created_at) VALUES (:t, :c, :p, :d, :cu, :l, 'requested', :n)"),
                  {"t": tenant_id, "c": call_id, "p": provider, "d": debit_id, "cu": customer_id, "l": language,
                   "n": now})
    return call_id


def context(engine: Engine, token: str) -> dict[str, Any]:
    """Everything the voice agent may say, resolved server-side from the signed token."""
    tenant_id, call_id = parse_token(token)
    with tenant_tx(tenant_id, engine) as c:
        r = c.execute(text(
              "SELECT k.call_id, k.provider, k.call_sid, k.debit_id, k.customer_id, k.language, "
              "t.name AS business, cu.display_name, "
            "d.amount_minor, d.scheduled_for, pl.name AS plan FROM comms.calls k JOIN core.tenants t ON "
            "t.tenant_id=k.tenant_id JOIN billing.customers cu ON cu.tenant_id=k.tenant_id AND "
            "cu.customer_id=k.customer_id LEFT JOIN billing.debits d ON d.tenant_id=k.tenant_id AND "
            "d.debit_id=k.debit_id LEFT JOIN billing.subscriptions su ON su.tenant_id=d.tenant_id AND "
            "su.subscription_id=d.subscription_id LEFT JOIN billing.plans pl ON pl.tenant_id=su.tenant_id AND "
              "pl.plan_id=su.plan_id WHERE k.tenant_id=:t AND k.call_id=:c AND k.transcript_enc IS NULL "
              "AND k.status IN ('requested','ringing','in_progress') AND k.ended_at IS NULL"),
            {"t": tenant_id, "c": call_id}).one_or_none()
    if r is None:
        raise CallTokenError("unknown call")
    amount = f"₹{int(r.amount_minor or 0) / 100:,.2f}" if r.amount_minor else ""
    return {"tenant_id": tenant_id, "call_id": call_id, "debit_id": r.debit_id, "customer_id": r.customer_id,
            "provider": r.provider, "expected_call_sid": r.call_sid,
            "language": r.language, "merchant": r.business, "amount_text": amount,
            "first_name": (r.display_name or "").split(" ")[0], "plan": r.plan or "",
            "due_text": f"{r.scheduled_for.day} {r.scheduled_for:%B}" if r.scheduled_for else ""}


def set_status(engine: Engine, tenant_id: str, call_id: str, status: str, *, call_sid: str | None = None,
               duration_s: int | None = None, now: datetime) -> None:
    with tenant_tx(tenant_id, engine) as c:
        c.execute(text(
            "UPDATE comms.calls SET status=:s, call_sid=coalesce(:sid, call_sid), duration_s=coalesce(:d, duration_s), "
            "started_at=CASE WHEN :s='in_progress' AND started_at IS NULL THEN CAST(:n AS timestamptz) ELSE started_at "
            "END, ended_at=CASE WHEN :s IN ('completed','no_answer','busy','failed','canceled') THEN "
            "CAST(:n AS timestamptz) ELSE ended_at END WHERE tenant_id=:t AND call_id=:c"),
            {"s": status, "sid": call_sid, "d": duration_s, "n": now, "t": tenant_id, "c": call_id})


def finish(engine: Engine, ctx: dict[str, Any], turns: list[dict[str, Any]], intent: str | None,
           now: datetime) -> dict[str, Any]:
    """Store the (already redacted) transcript encrypted and apply the call's outcome."""
    from nirantar.agents.promise import extract_promise_date

    tenant_id, call_id = ctx["tenant_id"], ctx["call_id"]
    caller_said = " ".join(t["text"] for t in turns if t.get("role") == "caller")
    effect: dict[str, Any] = {"intent": intent or "no_commitment"}
    with tenant_tx(tenant_id, engine) as c:
        call = c.execute(text("SELECT customer_id, debit_id, outcome, promise_id, transcript_enc IS NOT NULL AS done "
                              "FROM comms.calls WHERE tenant_id=:t AND call_id=:id FOR UPDATE"),
                         {"t": tenant_id, "id": call_id}).one()
        if call.customer_id != ctx["customer_id"] or call.debit_id != ctx.get("debit_id"):
            raise CallTokenError("call context changed")
        if call.done:
            return {"intent": call.outcome, "promise_id": call.promise_id, "duplicate": True}
        promise_id = None
        if intent == "promise_to_pay" and ctx.get("debit_id"):
            when = extract_promise_date(caller_said, now.date())
            c.execute(text("UPDATE ops.promises SET status='superseded', resolved_at=:n WHERE tenant_id=:t AND "
                           "debit_id=:d AND status='open'"), {"n": now, "t": tenant_id, "d": ctx["debit_id"]})
            promise_id = new_id("prm")
            c.execute(text("INSERT INTO ops.promises (tenant_id, promise_id, debit_id, customer_id, promised_date, "
                           "source, quote, status, created_at) VALUES (:t, :p, :d, :c, :pd, 'voice_note', :q, 'open', "
                           ":n)"),
                      {"t": tenant_id, "p": promise_id, "d": ctx["debit_id"], "c": ctx["customer_id"], "pd": when,
                       "q": caller_said[:300] or None, "n": now})
            effect["promised_date"] = when.isoformat() if when else None
        elif intent in ("hardship", "contact_review"):
            reason_text = ("hardship on a voice call" if intent == "hardship"
                           else "incomplete or unclear speech, check contact permission before outreach")
            c.execute(text("INSERT INTO ops.cases (tenant_id, case_id, kind, subject_id, customer_id, status, summary, "
                           "opened_at) VALUES (:t, :k, 'collections', :s, :c, 'escalated', CAST(:sum AS jsonb), :n)"),
                      {"t": tenant_id, "k": new_id("cas"), "s": ctx.get("debit_id") or call_id,
                       "c": ctx["customer_id"], "sum": json.dumps({"reason": reason_text,
                                                                   "contact_hold": True,
                                                                   "call_id": call_id}), "n": now})
        elif intent in ("dispute", "already_paid"):
            # a person checks: a disputed charge, or a payment the customer says they made (never charged twice)
            reason = {"dispute": "the customer disputed the charge on a voice call",
                      "already_paid": "the customer says they already paid — verify before any further contact"}
            c.execute(text("INSERT INTO ops.cases (tenant_id, case_id, kind, subject_id, customer_id, status, summary, "
                           "opened_at) VALUES (:t, :k, 'collections', :s, :c, :st, CAST(:sum AS jsonb), :n)"),
                      {"t": tenant_id, "k": new_id("cas"), "s": ctx.get("debit_id") or call_id,
                       "c": ctx["customer_id"], "st": "escalated" if intent == "dispute" else "open",
                       "sum": json.dumps({"reason": reason[intent], "contact_hold": True,
                                          "call_id": call_id}), "n": now})
        elif intent in ("opt_out", "wrong_person"):
            if intent == "opt_out":
                c.execute(text("INSERT INTO ops.cases (tenant_id,case_id,kind,subject_id,customer_id,status,"
                               "summary,opened_at) VALUES (:t,:id,'collections',:s,:c,'escalated',"
                               "CAST(:summary AS jsonb),:n)"),
                          {"t": tenant_id, "id": new_id("cas"), "s": ctx.get("debit_id") or call_id,
                           "c": ctx["customer_id"], "n": now,
                           "summary": json.dumps({"reason": "voice opt-out, review scope before other outreach",
                                                  "call_id": call_id, "contact_hold": True})})
            if intent == "wrong_person":
                c.execute(text("UPDATE billing.customers SET consents=jsonb_set(consents, '{wrong_number}', "
                               "'true'::jsonb) WHERE tenant_id=:t AND customer_id=:c"),
                          {"t": tenant_id, "c": ctx["customer_id"]})
            c.execute(text("UPDATE billing.customers SET consents = jsonb_set(consents, '{opted_out}', "
                           "to_jsonb(ARRAY(SELECT DISTINCT unnest(coalesce(ARRAY(SELECT jsonb_array_elements_text("
                           "consents->'opted_out')), '{}') || CAST(:channels AS text[]))))) "
                           "WHERE tenant_id=:t AND customer_id=:c"),
                      {"c": ctx["customer_id"], "t": tenant_id,
                       "channels": ["voice", "sms", "whatsapp"] if intent == "wrong_person" else ["voice"]})
        # Exotel reports a phone call's end (status, duration) by its own callback; a browser call ends with the stream
        c.execute(text("UPDATE comms.calls SET status = CASE WHEN provider='browser' THEN 'completed' ELSE status END, "
                       "ended_at = CASE WHEN provider='browser' THEN coalesce(ended_at, :n) ELSE ended_at END, "
                       "outcome=:o, transcript_enc=:tr, promise_id=:p WHERE tenant_id=:t AND call_id=:c"),
                  {"o": effect["intent"], "tr": crypto.encrypt(json.dumps(turns, ensure_ascii=False), tenant_id),
                   "p": promise_id, "t": tenant_id, "c": call_id, "n": now})
    effect["promise_id"] = promise_id
    return effect


def transcript(engine: Engine, tenant_id: str, call_id: str) -> list[dict[str, Any]]:
    with tenant_tx(tenant_id, engine) as c:
        enc: Any = c.execute(text("SELECT transcript_enc FROM comms.calls WHERE tenant_id=:t AND call_id=:c"),
                        {"t": tenant_id, "c": call_id}).scalar_one()
    out: list[dict[str, Any]] = json.loads(crypto.decrypt(bytes(enc), tenant_id)) if enc else []
    return out
