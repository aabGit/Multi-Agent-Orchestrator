"""Optional Kafka producer. App still works if Kafka is down or disabled.

Events: pdf.uploaded, chat.asked
Requires KAFKA_ENABLED=true and a broker (see docker-compose.yml).
"""

from __future__ import annotations

import json
import logging
from collections import deque
from datetime import datetime, timezone

from orchestrator.config import get_settings
from orchestrator.retry_util import retry_call

logger = logging.getLogger("orchestrator")
_RECENT: deque[dict] = deque(maxlen=30)


def publish(event: str, payload: dict) -> dict:
    settings = get_settings()
    body = {
        "event": event,
        "at": datetime.now(timezone.utc).isoformat(),
        **payload,
    }
    if not settings.kafka_enabled:
        logger.info("kafka_disabled event=%s", event)
        result = {"published": False, "reason": "KAFKA_ENABLED=false", "event": event}
        _RECENT.appendleft({**body, **result})
        return result

    def _send() -> None:
        from kafka import KafkaProducer

        producer = KafkaProducer(
            bootstrap_servers=settings.kafka_bootstrap,
            value_serializer=lambda v: json.dumps(v).encode("utf-8"),
            request_timeout_ms=2000,
            api_version_auto_timeout_ms=2000,
        )
        producer.send(settings.kafka_topic, body)
        producer.flush(timeout=2)
        producer.close()

    try:
        retry_call(_send, attempts=3, label="kafka.publish")
        logger.info("kafka_ok event=%s topic=%s", event, settings.kafka_topic)
        result = {"published": True, "event": event, "topic": settings.kafka_topic}
        _RECENT.appendleft({**body, **result})
        return result
    except Exception as exc:  # noqa: BLE001
        logger.error("kafka_fail event=%s error=%s", event, exc)
        result = {"published": False, "reason": str(exc)[:200], "event": event}
        _RECENT.appendleft({**body, **result})
        return result


def recent_events() -> list[dict]:
    return list(_RECENT)
