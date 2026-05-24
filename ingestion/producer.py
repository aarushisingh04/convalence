from __future__ import annotations

import json
import os
from typing import Any
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from kafka import KafkaProducer


RAW_CONVERSATIONS_TOPIC = os.getenv("RAW_CONVERSATIONS_TOPIC", "raw-conversations")


def build_producer() -> "KafkaProducer":
    # JSON serialization keeps the queue payload language-agnostic for future consumers.
    from kafka import KafkaProducer

    return KafkaProducer(
        bootstrap_servers=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092"),
        value_serializer=lambda value: json.dumps(value).encode("utf-8"),
    )


def enqueue_conversation(producer: "KafkaProducer", message: dict[str, Any]) -> None:
    producer.send(RAW_CONVERSATIONS_TOPIC, value=message)
    # Flushing trades a small latency cost for predictability in an assignment demo.
    producer.flush()
