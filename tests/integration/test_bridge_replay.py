"""Controlled replay through PostgreSQL, the operator API, local Redpanda and a fresh Redis-backed runner."""
from __future__ import annotations

import time
from datetime import UTC, datetime
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
import redis
from confluent_kafka import Consumer
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from nirantar.api.app import create_app
from nirantar.api.deps import Services
from nirantar.billing.service import create_tenant
from nirantar.contracts.events import make_event
from nirantar.core.ids import new_id
from nirantar.db.session import tenant_tx
from nirantar.db.stores import Outbox
from nirantar.events import kafka_topic
from nirantar.events.relay import DEFAULT_RELAY_URL, KafkaProducer, relay_once
from nirantar.security.keys import create_principal, issue_api_key, revoke_api_key
from nirantar.services.bridge import BridgeRunner, EventBridge, RedisSeen


@pytest.mark.integration
@pytest.mark.asyncio
async def test_dead_letter_replay_after_operator_fix_and_runner_restart(app_engine, monkeypatch):
    if app_engine.url.database != "nirantar_test" or app_engine.url.host not in ("localhost", "127.0.0.1"):
        pytest.skip("requires isolated local database")
    tenant = new_id("ten")
    event = make_event(event_type="payment.failed", version=1, tenant_id=tenant, subject_id=new_id("pay"),
                       payload={"error_code": "BAD_REQUEST_ERROR"}, source="test", occurred_at=datetime.now(UTC))
    with tenant_tx(tenant, app_engine) as c:
        create_tenant(c, tenant, "Controlled replay", {"synthetic": True})
        Outbox(c).add(event)
        c.execute(text("UPDATE events.outbox SET published_at=now() WHERE event_id=:e"), {"e": event.event_id})

    monkeypatch.setenv("NIRANTAR_KAFKA_TOPIC_PREFIX", new_id("replay"))
    broker = "localhost:19092"
    cache = redis.Redis(host="localhost", port=6379, socket_timeout=3)
    producer = KafkaProducer(broker)
    consumer = Consumer({"bootstrap.servers": broker, "group.id": new_id("grp"),
                         "auto.offset.reset": "earliest", "enable.auto.commit": False})
    engine = create_engine(make_url(DEFAULT_RELAY_URL).set(database="nirantar_test"))
    pid = create_principal(app_engine, tenant, "operator", "user", ["owner"])
    key = issue_api_key(app_engine, tenant, pid)
    try:
        bridge = EventBridge(app_engine, Mock(), Mock())
        with monkeypatch.context() as patch:
            patch.setattr(bridge, "handle", AsyncMock(side_effect=ValueError("controlled failure")))
            runner = BridgeRunner(bridge, RedisSeen(cache, ttl_s=300), dlq_producer=producer, max_attempts=1)
            assert await runner.process(event.model_dump_json().encode()) == "dead_lettered"
        assert not RedisSeen(cache).seen(event.event_id)
        transport = httpx.ASGITransport(app=create_app(Services(engine=app_engine)))
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            path = f"/v1/events/dead-letters/{event.event_id}/replay"
            headers = {"Authorization": f"Bearer {key.plaintext}"}
            body = {"reason": "controlled handler restored"}
            assert (await client.post(path, headers=headers, json=body)).status_code == 200
            assert (await client.post(path, headers=headers, json=body)).status_code == 404
        assert relay_once(engine, producer, tenant_id=tenant) == 1
        consumer.subscribe([kafka_topic("payment")])
        until = time.monotonic() + 30
        while time.monotonic() < until:
            msg = consumer.poll(1)
            if msg is not None and not msg.error():
                break
        else:
            pytest.fail("replayed event never reached Redpanda")
        raw = msg.value()
        assert msg.key() == f"{tenant}:{event.subject_id}".encode()
        assert await BridgeRunner(bridge, RedisSeen(cache, ttl_s=300)).process(raw) == "no_debit"
        assert RedisSeen(cache).seen(event.event_id)
        restarted = BridgeRunner(EventBridge(app_engine, Mock(), Mock()), RedisSeen(cache))
        assert await restarted.process(raw) == "duplicate"
        consumer.commit(message=msg, asynchronous=False)
        assert relay_once(engine, producer, tenant_id=tenant) == 0
    finally:
        consumer.close()
        engine.dispose()
        cache.close()
        revoke_api_key(app_engine, tenant, key.key_id)
