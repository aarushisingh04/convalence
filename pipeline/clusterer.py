from __future__ import annotations

import importlib
import os
import uuid
from collections import defaultdict
from typing import TYPE_CHECKING, Any

import numpy as np
from sqlalchemy import update

from store.db import session_scope
from store.models import Cluster, ClusteringRun, Conversation

if TYPE_CHECKING:
    from qdrant_client import QdrantClient


COLLECTION_NAME = "conversations"


def get_qdrant_client() -> "QdrantClient":
    from qdrant_client import QdrantClient

    return QdrantClient(url=os.getenv("QDRANT_URL", "http://localhost:6333"))


def get_umap_module():
    return importlib.import_module("umap")


def get_hdbscan_module():
    return importlib.import_module("hdbscan")


def fetch_all_vectors() -> list[dict[str, Any]]:
    client = get_qdrant_client()
    records: list[dict[str, Any]] = []
    offset = None

    while True:
        points, offset = client.scroll(
            collection_name=COLLECTION_NAME,
            with_vectors=True,
            with_payload=True,
            limit=256,
            offset=offset,
        )
        records.extend(
            {
                "conversation_id": point.payload["conversation_id"],
                "vector": point.vector,
                "payload": point.payload,
            }
            for point in points
        )
        if offset is None:
            return records


def cluster_vectors(min_cluster_size: int | None = None) -> dict[str, uuid.UUID]:
    records = fetch_all_vectors()
    if not records or len(records) < 3:
        return {}

    min_cluster_size = min_cluster_size or int(os.getenv("CLUSTER_MIN_SIZE", "5"))
    matrix = np.array([record["vector"] for record in records], dtype=float)
    umap_module = get_umap_module()
    hdbscan_module = get_hdbscan_module()
    n_neighbors = min(15, len(records) - 1)
    # Small demo datasets can break UMAP's spectral initialization if the target dimensionality is too high.
    n_components = min(10, max(2, len(records) - 2))

    # UMAP first is intentional because HDBSCAN behaves much more reliably on reduced semantic manifolds.
    reducer = umap_module.UMAP(
        n_components=n_components,
        n_neighbors=n_neighbors,
        min_dist=0.0,
        metric="cosine",
        init="random",
    )
    reduced = reducer.fit_transform(matrix)

    clusterer = hdbscan_module.HDBSCAN(
        min_cluster_size=min_cluster_size,
        min_samples=3,
        metric="euclidean",
        cluster_selection_method="eom",
    )
    labels = clusterer.fit_predict(reduced)

    grouped: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for record, label in zip(records, labels, strict=True):
        grouped[int(label)].append(record)

    run = ClusteringRun(
        n_conversations=len(records),
        n_clusters=len([label for label in grouped.keys() if label != -1]),
        params={
            "min_cluster_size": min_cluster_size,
            "min_samples": 3,
            "umap_n_components": n_components,
            "umap_n_neighbors": n_neighbors,
        },
    )

    assignments: dict[str, uuid.UUID] = {}
    with session_scope() as session:
        session.add(run)
        session.flush()

        # Clearing previous assignments ensures conversations that become noise do not keep stale clusters.
        session.execute(update(Conversation).values(cluster_id=None))

        for label, members in grouped.items():
            if label == -1:
                continue

            sentiments = [member["payload"].get("sentiment_score", 0.0) for member in members]
            cluster = Cluster(
                label=f"Cluster {label}",
                insight="Pending label generation",
                size=len(members),
                sentiment_avg=float(sum(sentiments) / max(len(sentiments), 1)),
                run_id=run.id,
            )
            session.add(cluster)
            session.flush()

            member_ids = [uuid.UUID(member["conversation_id"]) for member in members]
            for conversation in session.query(Conversation).filter(Conversation.id.in_(member_ids)).all():
                conversation.cluster_id = cluster.id
                assignments[str(conversation.id)] = cluster.id

    return assignments
