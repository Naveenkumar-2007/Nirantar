from __future__ import annotations

import json
import os
import time
from datetime import UTC, datetime

import pytest
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url

from nirantar.contracts.events import EventEnvelope, make_event
from nirantar.core.ids import new_id
from nirantar.db.session import tenant_tx
from nirantar.db.stores import Outbox
from nirantar.events import kafka_topic
from nirantar.events.consumer import ProcessResult, SeenStore, process_message
from nirantar.events.relay import DEFAULT_RELAY_URL, KafkaProducer, relay_once

pytestmark = pytest.mark.integration
NOW = datetime(2026, 9, 28, 10, tzinfo=UTC)


def _kafka_up() -> bool:
    try:
        from confluent_kafka.admin import AdminClient

        AdminClient({"bootstrap.servers": "localhost:19092"}).list_topics(timeout=3)
        return True
    except Exception:
        return False


def test_outbox_relay_publishes_exactly_the_committed_events(
    app_engine: Engine, monkeypatch: pytest.MonkeyPatch,
) -> None:
    if not _kafka_up():
        pytest.skip("Redpanda not reachable")
    from confluent_kafka import Consumer

    tenant = new_id("ten")
    evt = make_event(
        event_type="payment.failed", version=1, tenant_id=tenant, subject_id=new_id("pay"),
        payload={"error_code": "BAD_REQUEST_ERROR"}, source="test", occurred_at=NOW,
    )
    with tenant_tx(tenant, app_engine) as c:
        c.execute(text("INSERT INTO core.tenants (tenant_id, name) VALUES (:t, 'x')"), {"t": tenant})
        Outbox(c).add(evt)

    # a rolled-back transaction must never reach Kafka
    ghost = make_event(
        event_type="payment.failed", version=1, tenant_id=tenant, subject_id="pay_ghost",
        payload={}, source="test", occurred_at=NOW,
    )
    with pytest.raises(RuntimeError), tenant_tx(tenant, app_engine) as c:
        Outbox(c).add(ghost)
        raise RuntimeError("simulated failure after state change")

    monkeypatch.setenv("NIRANTAR_KAFKA_TOPIC_PREFIX", new_id("relay"))
    consumer = Consumer(
        {"bootstrap.servers": "localhost:19092", "group.id": new_id("grp"), "auto.offset.reset": "earliest"}
    )
    consumer.subscribe([kafka_topic("payment")])
    relay_url = make_url(os.environ.get("RELAY_DATABASE_URL", DEFAULT_RELAY_URL)).set(database=app_engine.url.database)
    eng = create_engine(relay_url)
    class LostAcknowledgement(KafkaProducer):
        def flush(self, timeout: float) -> int:
            # Deliver to the real local broker, then simulate losing its acknowledgement.
            assert super().flush(timeout) == 0
            return 1

    try:
        with pytest.raises(RuntimeError, match="flush timed out"):
            relay_once(eng, LostAcknowledgement("localhost:19092"), tenant_id=tenant)
        with eng.begin() as c:
            assert c.execute(text("SELECT published_at FROM events.outbox WHERE tenant_id=:t AND event_id=:e"),
                             {"t": tenant, "e": evt.event_id}).scalar_one() is None
        producer = KafkaProducer("localhost:19092")
        assert relay_once(eng, producer, tenant_id=tenant) == 1
        assert relay_once(eng, producer, tenant_id=tenant) == 0

        found: list[EventEnvelope] = []
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline and len(found) < 2:
            msg = consumer.poll(1.0)
            if msg is None or msg.error():
                continue
            found.append(EventEnvelope.model_validate(json.loads(msg.value())))
        assert [item.event_id for item in found] == [evt.event_id, evt.event_id]
        assert all(item.payload_sha256 == evt.payload_sha256 for item in found)
        assert all(item.event_id != ghost.event_id for item in found)
        handled: list[str] = []
        seen, result = SeenStore(), ProcessResult()
        for item in found:
            process_message(item.model_dump_json().encode(), lambda e: handled.append(e.event_id), seen, result)
        assert handled == [evt.event_id] and result.duplicates == 1
    finally:
        consumer.close()
        eng.dispose()


def test_consumer_dedupes_and_dead_letters() -> None:
    evt = make_event(
        event_type="payment.captured", version=1, tenant_id="ten_alpha", subject_id="pay_1",
        payload={"amount_minor": 99900}, source="test", occurred_at=NOW,
    )
    raw = evt.model_dump_json().encode()
    calls: list[str] = []
    seen, result = SeenStore(), ProcessResult()
    process_message(raw, lambda e: calls.append(e.event_id), seen, result)
    process_message(raw, lambda e: calls.append(e.event_id), seen, result)
    assert calls == [evt.event_id] and result.duplicates == 1

    def boom(_: EventEnvelope) -> None:
        raise ValueError("downstream failure")

    other = make_event(
        event_type="payment.captured", version=1, tenant_id="ten_alpha", subject_id="pay_2",
        payload={}, source="test", occurred_at=NOW,
    )
    process_message(other.model_dump_json().encode(), boom, seen, result)
    process_message(b"{not json", boom, seen, result)
    tampered = json.loads(raw)
    tampered["event_id"] = "evt_x"
    tampered["payload"] = {"amount_minor": 1}
    process_message(json.dumps(tampered).encode(), boom, seen, result)
    assert len(result.dead_lettered) == 3
    assert "downstream failure" in result.dead_lettered[0][1]
