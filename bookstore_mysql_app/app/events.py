import json
import os
from datetime import UTC, datetime
from decimal import Decimal
from enum import Enum
from typing import Any

from kafka import KafkaProducer
from kafka.errors import KafkaError


BOOK_EVENTS_TOPIC = "bookstore.books"


class EventPublisher:
    def __init__(self) -> None:
        self._producer: KafkaProducer | None = None
        self.enabled = os.getenv("KAFKA_ENABLED", "true").lower() == "true"
        self.bootstrap_servers = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "127.0.0.1:9092")

    def publish(self, event_type: str, payload: dict[str, Any]) -> None:
        if not self.enabled:
            return

        event = {
            "event_type": event_type,
            "occurred_at": datetime.now(UTC).isoformat(),
            "payload": payload,
        }
        try:
            producer = self._get_producer()
            producer.send(BOOK_EVENTS_TOPIC, event)
            producer.flush(timeout=2)
        except KafkaError:
            self.close()

    def close(self) -> None:
        if self._producer is not None:
            self._producer.close(timeout=2)
            self._producer = None

    def _get_producer(self) -> KafkaProducer:
        producer = self._producer
        if producer is None:
            producer = KafkaProducer(
                bootstrap_servers=self.bootstrap_servers,
                value_serializer=lambda value: json.dumps(
                    value,
                    default=self._json_default,
                ).encode("utf-8"),
                retries=3,
                linger_ms=10,
            )
            self._producer = producer
        return producer

    @staticmethod
    def _json_default(value: Any) -> str:
        if isinstance(value, Decimal):
            return str(value)
        if isinstance(value, Enum):
            return str(value.value)
        return str(value)


publisher = EventPublisher()
