"""Event backbone: outbox relay, typed consumers, dead-letter handling."""

import os


def kafka_topic(event_topic: str) -> str:
    """'payment' -> 'nirantar.payment'."""
    return f"{os.environ.get('NIRANTAR_KAFKA_TOPIC_PREFIX', 'nirantar')}.{event_topic}"
