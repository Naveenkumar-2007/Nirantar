"""LLM gateway v2 (ADR-0033): every AI call is metered per business; over budget or rate, the AI steps aside and the
deterministic path runs. Hashes only — the customer's words never land in the usage log."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest
from pydantic import BaseModel
from sqlalchemy import Engine, text

from nirantar.billing.service import create_tenant
from nirantar.core.ids import new_id
from nirantar.db.session import tenant_tx
from nirantar.llm.gateway import LLMBudgetExceeded, LLMGateway, StubProvider
from nirantar.llm.usage import cost_usd_micro, llm_scope, summary
from nirantar.settings import service as settings

pytestmark = pytest.mark.integration


class Out(BaseModel):
    ok: bool


def test_external_provider_permission_does_not_extend_to_another_tenant_or_fallback(app_engine, monkeypatch):
    from nirantar.llm.gateway import OpenAICompatibleProvider

    a, b = new_id("ten"), new_id("ten")
    gw = LLMGateway({name: OpenAICompatibleProvider(name, "https://example.invalid", "test")
                     for name in ("groq", "sarvam")}, routes={"fast": [("groq", "m"), ("sarvam", "s")]})
    monkeypatch.delenv("NIRANTAR_LLM_TENANT_PROVIDERS", raising=False)
    with llm_scope(app_engine, a):
        assert gw._chain("fast") == []
        monkeypatch.setenv("NIRANTAR_LLM_TENANT_PROVIDERS", f"{a}/groq")
        assert gw._chain("fast") == [("groq", "m")]
    with llm_scope(app_engine, b):
        assert gw._chain("fast") == []
    monkeypatch.setenv("NIRANTAR_ENV", "production")
    assert gw._chain("fast") == []


def _gw(prompt_tokens: int = 1000, completion_tokens: int = 200) -> LLMGateway:
    class P(StubProvider):
        def complete(self, model: str, messages: list[dict[str, str]], **_: object) -> tuple[str, dict[str, int]]:
            return json.dumps({"ok": True}), {"prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens}

    return LLMGateway({"groq": P(lambda m: "")}, routes={"fast": [("groq", "openai/gpt-oss-20b")]})


def _ask(gw: LLMGateway) -> None:
    gw.complete_json(tier="fast", task="t", system="s", user="u", schema=Out,
                     untrusted={"customer_said": "my number is 9876543210, pay later"})


def _tenant(engine: Engine, **ai: object) -> str:
    t = new_id("ten")
    with tenant_tx(t, engine) as c:
        create_tenant(c, t, "Metered", {"synthetic": True})
        if ai:
            settings.update(c, t, "ai", {"monthly_budget_usd": 5.0, "max_calls_per_minute": 60, **ai},
                            actor="user:test", reason="test", now=datetime.now(UTC), expected_version=0)
    return t


def test_calls_are_metered_per_business_and_never_store_text(app_engine: Engine) -> None:
    t, other = _tenant(app_engine), _tenant(app_engine)
    gw = _gw()
    with llm_scope(app_engine, t):
        _ask(gw)
        _ask(gw)
    _ask(gw)                                                   # outside a scope: platform work, not metered
    s = summary(app_engine, t, datetime.now(UTC))
    assert s["calls"] == 2 and s["failed"] == 0
    row = s["by_task_model"][0]
    assert (row["model"], row["tokens_in"], row["tokens_out"]) == ("openai/gpt-oss-20b", 2000, 400)
    assert row["cost_usd"] == pytest.approx(2 * cost_usd_micro("openai/gpt-oss-20b", 1000, 200) / 1e6)
    assert summary(app_engine, other, datetime.now(UTC))["calls"] == 0          # isolated per business
    with tenant_tx(t, app_engine) as c:
        stored = json.dumps([dict(r._mapping) for r in c.execute(text("SELECT * FROM ai.llm_calls"))], default=str)
    assert "9876543210" not in stored and "pay later" not in stored            # hashes only


@pytest.mark.parametrize("failure", ["schema", "timeout"])
def test_retry_and_fallback_respect_remaining_calls(app_engine: Engine, failure: str) -> None:
    import httpx

    def broken(_: object) -> str:
        if failure == "timeout":
            raise httpx.ReadTimeout("fixture")
        return "invalid"

    tenant = _tenant(app_engine, max_calls_per_minute=2)
    gw = LLMGateway({"first": StubProvider(broken), "second": StubProvider(lambda _: '{"ok":true}')},
                    routes={"fast": [("first", "a"), ("second", "b")]})
    with llm_scope(app_engine, tenant):
        _ask(_gw())
        with pytest.raises(LLMBudgetExceeded):
            _ask(gw)
    assert len(gw.records) == 1 and not gw.records[0].ok
    assert summary(app_engine, tenant, datetime.now(UTC))["calls"] == 2


def test_over_budget_or_rate_the_ai_steps_aside(app_engine: Engine) -> None:
    broke = _tenant(app_engine, monthly_budget_usd=0.0)
    with llm_scope(app_engine, broke), pytest.raises(LLMBudgetExceeded):
        _ask(_gw())
    busy = _tenant(app_engine, max_calls_per_minute=2)
    gw = _gw()
    with llm_scope(app_engine, busy):
        _ask(gw)
        _ask(gw)
        with pytest.raises(LLMBudgetExceeded):
            _ask(gw)


def test_an_over_budget_business_still_gets_its_message_from_the_template(app_engine: Engine) -> None:
    """The fallback is the whole point: no AI budget never means no recovery."""
    from nirantar.agents.conversation import DraftIn, draft

    broke = _tenant(app_engine, monthly_budget_usd=0.0)
    from nirantar.core.money import Money

    with llm_scope(app_engine, broke):
        out = draft(DraftIn(customer_name="Asha", language="en", amount=Money.of("10"), plan_name="Chai Club",
                            failure_category="NOT_PAID", template="Hi {name}, {amount} for {plan}: {link}",
                            template_ref="whatsapp.recovery@en:v1", template_language="en"), _gw())
    assert out.source == "template" and "{link}" in out.text_with_placeholder


def test_unknown_models_are_never_free() -> None:
    assert cost_usd_micro("someone/new-model", 1_000_000, 0) == 1_000_000      # the `default` row: $1 / 1M in
