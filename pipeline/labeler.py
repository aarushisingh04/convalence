from __future__ import annotations

import os
import re
import uuid
from collections import defaultdict

from openai import OpenAI

from store.db import session_scope
from store.models import Cluster, Conversation


PROMPT_TEMPLATE = """You are a product analytics assistant.
Below are user messages from a single conversation cluster.
Write a 2-sentence insight for a Product Manager.
- First sentence: what users are asking or experiencing (include a percentage if the trend is obvious)
- Second sentence: the implied product action

Messages:
{messages}
"""


def get_client() -> OpenAI:
    return OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


def build_cluster_label(insight: str) -> str:
    first_sentence = insight.split(".")[0].strip()
    concise = re.split(r",| with | while | and ", first_sentence, maxsplit=1)[0].strip()
    concise = concise.rstrip(":;,- ")
    return concise[:80] if concise else "Cluster insight"


def build_cluster_samples() -> dict[str, list[str]]:
    with session_scope() as session:
        rows = (
            session.query(Conversation.cluster_id, Conversation.raw_text)
            .filter(Conversation.cluster_id.is_not(None))
            .order_by(Conversation.ingested_at.desc())
            .all()
        )

    grouped: dict[str, list[str]] = defaultdict(list)
    for cluster_id, raw_text in rows:
        if raw_text and len(grouped[str(cluster_id)]) < 20:
            grouped[str(cluster_id)].append(raw_text)
    return grouped


def label_clusters() -> int:
    grouped = build_cluster_samples()
    if not grouped:
        return 0

    client = get_client()
    updated = 0
    with session_scope() as session:
        for cluster_id, messages in grouped.items():
            cluster = session.get(Cluster, uuid.UUID(cluster_id))
            if cluster is None:
                continue

            prompt = PROMPT_TEMPLATE.format(messages="\n\n".join(f"- {message}" for message in messages))
            response = client.responses.create(
                model=os.getenv("LABEL_MODEL", "gpt-4o-mini"),
                input=prompt,
                max_output_tokens=180,
            )
            insight = response.output_text.strip()
            if not insight:
                continue

            cluster.insight = insight
            # A short label is easier to scan in demos than a near-full sentence.
            cluster.label = build_cluster_label(insight)
            updated += 1

    return updated
