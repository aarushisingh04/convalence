from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from store.db import get_session
from store.models import Cluster, Conversation


router = APIRouter(tags=["clusters"])


@router.get("/clusters/{cluster_id}/conversations")
def get_cluster_conversations(
    cluster_id: str,
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    session: Session = Depends(get_session),
) -> dict:
    cluster = session.get(Cluster, cluster_id)
    if cluster is None:
        raise HTTPException(status_code=404, detail="Cluster not found")

    query = session.query(Conversation).filter(Conversation.cluster_id == cluster.id)
    total = query.count()
    conversations = query.order_by(Conversation.ingested_at.desc()).offset(offset).limit(limit).all()

    return {
        "cluster_id": str(cluster.id),
        "label": cluster.label,
        "insight": cluster.insight,
        "run_id": str(cluster.run_id),
        "total": total,
        "offset": offset,
        "limit": limit,
        "conversations": [
            {
                "conversation_id": str(conversation.id),
                "session_id": conversation.session_id,
                "agent_id": conversation.agent_id,
                "sentiment_score": conversation.sentiment_score,
                "raw_text": conversation.raw_text,
                "turns": conversation.turns,
            }
            for conversation in conversations
        ],
    }
