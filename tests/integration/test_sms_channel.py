"""SMS over DLT (ADR-0036), Exotel faked: only a registered template's exact text goes out; a mismatch is refused
loudly (the operator would drop it silently); delivery reports move a message forward only."""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any
from urllib.parse import parse_qs

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from nirantar.api.app import create_app
from nirantar.api.deps import Services
from nirantar.billing.service import NewCustomer, create_customer, create_tenant
from nirantar.channels.sink import ChannelSink, TemplateNotApproved
from nirantar.channels.sms import ExotelSms, check_dlt, to_dlt_text
from nirantar.comms.sink import OutboundTemplate
from nirantar.core.ids import new_id
from nirantar.db.session import tenant_tx
from nirantar.settings import templates

pytestmark = pytest.mark.integration
KEY = "sms.predebit_notice"


@pytest.fixture()
def world(app_engine: Engine, owner_engine: Engine) -> Iterator[dict[str, Any]]:
    t = new_id("ten")
    with tenant_tx(t, app_engine) as c:
        create_tenant(c, t, "Chai Club", {"synthetic": True})
        cust = create_customer(c, t, NewCustomer("S-1", "Asha Rao", "+919000007777", None, "en"))
    with owner_engine.begin() as c:
        c.execute(text("INSERT INTO config.sms_templates (template_key, language, dlt_template_id, registered_text, "
                       "sms_type) VALUES (:k, 'en', '1107170000000000001', :t, 'service') ON CONFLICT (template_key, "
                       "language) DO UPDATE SET registered_text=EXCLUDED.registered_text, active=true"),
                  {"k": KEY, "t": to_dlt_text(templates.platform_default(KEY, "en") or "")})
    sent: list[dict[str, list[str]]] = []

    def handler(req: httpx.Request) -> httpx.Response:
        sent.append(parse_qs(req.content.decode()))
        return httpx.Response(200, json={"SMSMessage": {"Sid": f"sms{len(sent)}", "Status": "queued"}})

    sms = ExotelSms("acct", "key", "token", "api.exotel.com", "CHAICL", "1101000000000000001",
                    client=httpx.Client(transport=httpx.MockTransport(handler)))
    sink = ChannelSink(app_engine, None, None, sms=sms, sms_status_url="https://api.example/webhooks/exotel-sms")
    yield {"tenant": t, "customer": cust, "sink": sink, "sent": sent}


def _notice(amount: str = "₹999.00", date: str = "30 Oct", plan: str = "Chai Club Monthly") -> tuple[str, OutboundTemplate]:
    vals = {"amount": amount, "date": date, "plan": plan}
    return templates.render(templates.platform_default(KEY, "en") or "", vals), OutboundTemplate(KEY, "en", vals)


def test_a_registered_notice_goes_out_with_its_dlt_ids(app_engine: Engine, world: dict[str, Any]) -> None:
    body, tpl = _notice()
    assert "sms" in world["sink"].channels
    sid = world["sink"].send("sms", world["customer"], body, datetime.now(UTC), tenant_id=world["tenant"],
                             template=tpl)
    req = world["sent"][0]
    assert req["To"] == ["919000007777"] and req["From"] == ["CHAICL"] and req["Body"] == [body]
    assert req["DltEntityId"] == ["1101000000000000001"] and req["DltTemplateId"] == ["1107170000000000001"]
    assert req["StatusCallback"] == [f"https://api.example/webhooks/exotel-sms/{world['tenant']}"]
    with tenant_tx(world["tenant"], app_engine) as c:
        row = c.execute(text("SELECT channel, status, template_ref FROM comms.messages WHERE message_id=:m"),
                        {"m": sid}).one()
    assert tuple(row) == ("sms", "sent", "dlt:1107170000000000001")


@pytest.mark.parametrize("body", [
    "Reminder: ₹999.00 will be debited on 30 Oct for your plan. Pay now at http://x.example",   # edited text
    "Reminder: ₹999.00 will be debited on 30 Oct for your " + "x" * 40 + ". Reply STOP to manage your mandate.",
])
def test_text_the_operator_would_drop_is_refused_before_sending(world: dict[str, Any], body: str) -> None:
    _, tpl = _notice()
    with pytest.raises(TemplateNotApproved):
        world["sink"].send("sms", world["customer"], body, datetime.now(UTC), tenant_id=world["tenant"], template=tpl)
    assert world["sent"] == []


def test_no_registered_template_no_sms(world: dict[str, Any]) -> None:
    with pytest.raises(TemplateNotApproved):
        world["sink"].send("sms", world["customer"], "hello", datetime.now(UTC), tenant_id=world["tenant"],
                           template=OutboundTemplate("sms.unknown", "en", {}))


def test_delivery_reports_only_move_forward(app_engine: Engine, owner_engine: Engine, world: dict[str, Any]) -> None:
    body, tpl = _notice()
    sid = world["sink"].send("sms", world["customer"], body, datetime.now(UTC), tenant_id=world["tenant"],
                             template=tpl)
    api = TestClient(create_app(Services(engine=app_engine, owner_engine=owner_engine)))
    url = f"/webhooks/exotel-sms/{world['tenant']}"
    assert api.post(url, data={"SmsSid": sid, "Status": "delivered"}).json() == {"updated": 1}
    assert api.post(url, data={"SmsSid": sid, "Status": "failed"}).json() == {"updated": 0}      # never backwards
    assert api.post(url, data={"SmsSid": "smsUNKNOWN", "Status": "delivered"}).json() == {"updated": 0}
    assert api.post(url, content=json.dumps({"Status": "delivered"}),
                    headers={"Content-Type": "application/json"}).status_code == 400


def test_dlt_matching_is_exact() -> None:
    reg = "Reminder: {#var#} will be debited on {#var#}."
    check_dlt("Reminder: ₹5.00 will be debited on 1 Nov.", reg)
    for bad in ("Reminder: ₹5.00 will be debited on 1 Nov", "reminder: ₹5.00 will be debited on 1 Nov.",
                "Reminder:  will be debited on 1 Nov."):
        with pytest.raises(Exception, match="DLT"):
            check_dlt(bad, reg)
