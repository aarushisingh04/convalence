from __future__ import annotations

from types import SimpleNamespace

from pipeline import clusterer


def test_fetch_all_vectors_scrolls_all_pages(monkeypatch) -> None:
    pages = [
        (
            [
                SimpleNamespace(
                    payload={"conversation_id": "conv-1", "sentiment_score": 0.1},
                    vector=[0.1, 0.2],
                )
            ],
            "page-2",
        ),
        (
            [
                SimpleNamespace(
                    payload={"conversation_id": "conv-2", "sentiment_score": -0.2},
                    vector=[0.3, 0.4],
                )
            ],
            None,
        ),
    ]

    class FakeClient:
        def __init__(self) -> None:
            self.calls = []

        def scroll(self, **kwargs):
            self.calls.append(kwargs)
            return pages[len(self.calls) - 1]

    client = FakeClient()
    monkeypatch.setattr(clusterer, "get_qdrant_client", lambda: client)

    records = clusterer.fetch_all_vectors()

    assert [record["conversation_id"] for record in records] == ["conv-1", "conv-2"]
    assert client.calls[0]["offset"] is None
    assert client.calls[1]["offset"] == "page-2"


def test_cluster_vectors_returns_empty_for_too_few_records(monkeypatch) -> None:
    monkeypatch.setattr(
        clusterer,
        "fetch_all_vectors",
        lambda: [{"conversation_id": "conv-1", "vector": [0.1, 0.2], "payload": {}}],
    )

    assert clusterer.cluster_vectors(min_cluster_size=5) == {}
