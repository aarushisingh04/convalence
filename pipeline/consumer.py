from __future__ import annotations

import json
import os
import uuid
from typing import TYPE_CHECKING, Any

from store.db import session_scope
from store.models import Conversation

if TYPE_CHECKING:
    from kafka import KafkaConsumer


RAW_CONVERSATIONS_TOPIC = os.getenv("RAW_CONVERSATIONS_TOPIC", "raw-conversations")


def get_sentiment_analyzer():
    from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

    return SentimentIntensityAnalyzer()


def build_consumer() -> "KafkaConsumer":
    # A dedicated consumer group lets the pipeline advance independently from any future replay/debug consumers.
    from kafka import KafkaConsumer

    return KafkaConsumer(
        RAW_CONVERSATIONS_TOPIC,
        bootstrap_servers=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092"),
        group_id="sentiment-pipeline",
        auto_offset_reset="earliest",
        enable_auto_commit=True,
        value_deserializer=lambda value: json.loads(value.decode("utf-8")),
    )


def flatten_user_turns(turns: list[dict[str, Any]]) -> str:
    # Embedding only user text aligns the vector with the problem signal instead of agent boilerplate.
    return "\n".join(turn["content"].strip() for turn in turns if turn["role"] == "user").strip()


def persist_message(message: dict[str, Any]) -> Conversation:
    raw_text = flatten_user_turns(message["turns"])
    sentiment = get_sentiment_analyzer().polarity_scores(raw_text)["compound"] if raw_text else 0.0

    conversation = Conversation(
        id=uuid.UUID(message["conversation_id"]),
        session_id=message["session_id"],
        agent_id=message["agent_id"],
        turns=message["turns"],
        raw_text=raw_text,
        sentiment_score=sentiment,
    )

    with session_scope() as session:
        session.merge(conversation)

    return conversation


def consume_forever() -> None:
    consumer = build_consumer()
    for record in consumer:
        persist_message(record.value)


if __name__ == "__main__":
    consume_forever()
