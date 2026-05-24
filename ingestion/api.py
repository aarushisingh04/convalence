from __future__ import annotations

import uuid
from datetime import datetime, timezone
from functools import lru_cache

from fastapi import APIRouter, FastAPI, HTTPException, status

from ingestion.producer import build_producer, enqueue_conversation
from ingestion.schema import ConversationIn, ConversationQueued
from store.db import init_db


router = APIRouter(tags=["ingestion"])
app = FastAPI(title="Sentiment Analytics Ingestion API")


@lru_cache(maxsize=1)
def get_producer():
    return build_producer()


@app.on_event("startup")
def startup() -> None:
    # Auto-initializing tables makes `docker compose up` enough to start the demo environment.
    init_db()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/conversations", response_model=ConversationQueued, status_code=status.HTTP_202_ACCEPTED)
def post_conversation(payload: ConversationIn) -> ConversationQueued:
    conversation_id = str(uuid.uuid4())
    message = {
        "conversation_id": conversation_id,
        "session_id": payload.session_id,
        "agent_id": payload.agent_id,
        "turns": [turn.model_dump(mode="json") for turn in payload.turns],
        "queued_at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        enqueue_conversation(get_producer(), message)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Conversation queue unavailable: {exc}") from exc
    return ConversationQueued(conversation_id=conversation_id, status="queued")


app.include_router(router)
