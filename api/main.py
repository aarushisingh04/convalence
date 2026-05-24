from __future__ import annotations

from fastapi import FastAPI

from api.routes.clusters import router as clusters_router
from api.routes.insights import router as insights_router
from api.routes.search import router as search_router
from ingestion.api import router as ingestion_router
from store.db import init_db


app = FastAPI(title="Sentiment Analytics Query API")
app.include_router(ingestion_router)
app.include_router(insights_router)
app.include_router(clusters_router)
app.include_router(search_router)


@app.on_event("startup")
def startup() -> None:
    init_db()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
