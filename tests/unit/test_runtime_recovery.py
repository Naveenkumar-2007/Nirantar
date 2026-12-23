import asyncio
import hashlib
from collections import Counter
from datetime import UTC, datetime
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from redis.exceptions import RedisError

from nirantar.contracts.events import make_event
from nirantar.core.ids import new_id
from nirantar.evidence import objectstore
from nirantar.services.bridge import BridgeRunner, RedisSeen
from nirantar.services.runner import Services, supervise


@pytest.mark.asyncio
async def test_unconfirmed_dead_letter_keeps_kafka_offset_for_restart(monkeypatch):
    import confluent_kafka

    stop = asyncio.Event()
    msg = Mock()
    msg.error.return_value = None
    msg.value.return_value = b"\xff"
    consumer = Mock()
    consumer.poll.return_value = msg
    consumer.commit.side_effect = lambda **kwargs: stop.set()
    monkeypatch.setattr(confluent_kafka, "Consumer", lambda config: consumer)
    producer = Mock()
    producer.flush.side_effect = [1, 0]
    bridge = SimpleNamespace(stats=Counter())
    runner = BridgeRunner(bridge, Mock(), dlq_producer=producer)
    with pytest.raises(RuntimeError, match="dead-letter delivery timed out"):
        await runner.run_kafka(stop)
    consumer.commit.assert_not_called()
    consumer.close.assert_called_once()
    await runner.run_kafka(stop)
    consumer.commit.assert_called_once_with(message=msg, asynchronous=False)
    assert producer.produce.call_count == 2 and bridge.stats["invalid"] == 1


@pytest.mark.asyncio
async def test_redis_recovery_does_not_repeat_completed_handler():
    event = make_event(event_type="payment.failed", version=1, tenant_id=new_id("ten"), subject_id=new_id("pay"),
                       payload={}, source="test", occurred_at=datetime.now(UTC))
    cache = Mock()
    cache.exists.side_effect = [RedisError("read failed"), False, True]
    cache.set.side_effect = [RedisError("write failed"), True]
    bridge = SimpleNamespace(handle=AsyncMock(return_value="processed"), stats=Counter())
    runner = BridgeRunner(bridge, RedisSeen(cache), max_backoff_s=0.001)
    raw = event.model_dump_json().encode()
    assert await runner.process(raw) == "processed"
    assert await runner.process(raw) == "duplicate"
    bridge.handle.assert_awaited_once()
    assert cache.set.call_count == 2


@pytest.mark.asyncio
async def test_component_restarts_without_exposing_error_body():
    svc, stop = Services(), asyncio.Event()

    async def crash_once(component):
        if not component.restarts:
            raise ConnectionError("sensitive-details")
        assert svc.health()[0]
        assert "sensitive-details" not in str(svc.health())
        stop.set()

    await asyncio.wait_for(supervise(svc, "relay", crash_once, stop), timeout=5)
    assert svc.component("relay").restarts == 1


def test_evidence_outage_integrity_and_recovery(monkeypatch):
    client = Mock()
    monkeypatch.setattr(objectstore, "_client", lambda: client)
    digest = hashlib.sha256(b"original").hexdigest()
    uri = f"s3://{objectstore.BUCKET}/ten_test/dispute_pack/{digest}"
    with pytest.raises(ValueError):
        objectstore.get(uri, tenant_id="ten_other")
    client.get_object.assert_not_called()
    client.get_object.side_effect = [TimeoutError(), {"Body": BytesIO(b"altered")}, {"Body": BytesIO(b"original")}]
    with pytest.raises(TimeoutError):
        objectstore.get(uri)
    with pytest.raises(ValueError):
        objectstore.get(uri)
    assert objectstore.get(uri, tenant_id="ten_test", expected_sha256=digest) == b"original"
