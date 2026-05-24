from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from openai import OpenAI

from store.db import session_scope
from store.models import Conversation

if TYPE_CHECKING:
    from qdrant_client import QdrantClient


COLLECTION_NAME = "conversations"
EMBED_MODEL = os.getenv("EMBED_MODEL", "text-embedding-3-small")


def get_openai_client() -> OpenAI:
    return OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


def get_qdrant_client() -> "QdrantClient":
    from qdrant_client import QdrantClient

    return QdrantClient(url=os.getenv("QDRANT_URL", "http://localhost:6333"))


def ensure_collection(client: "QdrantClient") -> None:
    from qdrant_client.http import models as qdrant_models

    collections = {collection.name for collection in client.get_collections().collections}
    if COLLECTION_NAME in collections:
        return

    # Declaring the vector size once at collection creation prevents accidental mixed-model writes later.
    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=qdrant_models.VectorParams(size=1536, distance=qdrant_models.Distance.COSINE),
    )


def fetch_unembedded(limit: int = 100) -> list[Conversation]:
    with session_scope() as session:
        return (
            session.query(Conversation)
            .filter(Conversation.embedded_at.is_(None))
            .order_by(Conversation.ingested_at.asc())
            .limit(limit)
            .all()
        )


def embed_batch(limit: int = 100) -> int:
    conversations = fetch_unembedded(limit=limit)
    if not conversations:
        return 0

    client = get_openai_client()
    qdrant = get_qdrant_client()
    ensure_collection(qdrant)

    inputs = [conversation.raw_text for conversation in conversations]
    response = client.embeddings.create(model=EMBED_MODEL, input=inputs)

    points = []
    embedded_at = datetime.now(timezone.utc)
    from qdrant_client.http import models as qdrant_models

    for conversation, embedding in zip(conversations, response.data, strict=True):
        points.append(
            qdrant_models.PointStruct(
                id=str(conversation.id),
                vector=embedding.embedding,
                payload={
                    "conversation_id": str(conversation.id),
                    "session_id": conversation.session_id,
                    "sentiment_score": conversation.sentiment_score,
                    "ingested_at": conversation.ingested_at.isoformat(),
                    "raw_text": conversation.raw_text,
                },
            )
        )

    qdrant.upsert(collection_name=COLLECTION_NAME, points=points)

    with session_scope() as session:
        ids = [conversation.id for conversation in conversations]
        for conversation in session.query(Conversation).filter(Conversation.id.in_(ids)).all():
            conversation.embedded_at = embedded_at

    return len(conversations)
