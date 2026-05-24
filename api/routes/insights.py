from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from store.db import get_session
from store.models import Cluster, ClusteringRun, Conversation


router = APIRouter(tags=["insights"])


@router.get("/insights")
def list_insights(
    run_id: UUID | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    session: Session = Depends(get_session),
) -> list[dict]:
    if run_id is None:
        latest_run = session.query(ClusteringRun).order_by(ClusteringRun.ran_at.desc()).first()
        if latest_run is None:
            return []
        run_id = latest_run.id

    clusters = (
        session.query(Cluster)
        .filter(Cluster.run_id == run_id)
        .order_by(Cluster.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    response: list[dict] = []
    for cluster in clusters:
        sample_ids = [
            str(conversation.id)
            for conversation in (
                session.query(Conversation)
                .filter(Conversation.cluster_id == cluster.id)
                .order_by(Conversation.ingested_at.desc())
                .limit(3)
                .all()
            )
        ]
        response.append(
            {
                "cluster_id": str(cluster.id),
                "label": cluster.label,
                "insight": cluster.insight,
                "size": cluster.size,
                "sentiment_avg": cluster.sentiment_avg,
                "run_id": str(cluster.run_id),
                # Returning IDs instead of full transcripts keeps this endpoint PM-friendly and lightweight.
                "sample_conversations": sample_ids,
            }
        )
    return response
