from __future__ import annotations

import os
from typing import TYPE_CHECKING

from fastapi import APIRouter, HTTPException, Query
from openai import OpenAI

if TYPE_CHECKING:
    from qdrant_client import QdrantClient


router = APIRouter(tags=["search"])


def get_openai_client() -> OpenAI:
    return OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


def get_qdrant_client() -> "QdrantClient":
    from qdrant_client import QdrantClient

    return QdrantClient(url=os.getenv("QDRANT_URL", "http://localhost:6333"))


@router.get("/search")
def search_conversations(q: str = Query(..., min_length=3), limit: int = Query(5, ge=1, le=20)) -> list[dict]:
    try:
        embedding = get_openai_client().embeddings.create(
            model=os.getenv("EMBED_MODEL", "text-embedding-3-small"),
            input=[q],
        ).data[0].embedding
        query_response = get_qdrant_client().query_points(
            collection_name="conversations",
            query=embedding,
            limit=limit,
            with_payload=True,
        )
        hits = query_response.points
    except Exception as exc:
        # Surfacing dependency failures as 503s makes it clear the request is valid but the vector stack is unavailable.
        raise HTTPException(status_code=503, detail=f"Search dependency unavailable: {exc}") from exc

    return [
        {
            "conversation_id": hit.payload.get("conversation_id"),
            "session_id": hit.payload.get("session_id"),
            "sentiment_score": hit.payload.get("sentiment_score"),
            "raw_text": hit.payload.get("raw_text"),
            "score": hit.score,
        }
        for hit in hits
    ]
