from __future__ import annotations

import logging
import os
import threading
import time

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from pipeline.clusterer import cluster_vectors
from pipeline.consumer import consume_forever
from pipeline.embedder import embed_batch
from pipeline.labeler import label_clusters
from store.db import init_db

logger = logging.getLogger(__name__)


def run_embedding_job() -> None:
    try:
        embed_batch(limit=100)
    except Exception:
        logger.exception("Embedding job failed")


def run_clustering_job() -> None:
    try:
        assignments = cluster_vectors()
        if assignments:
            label_clusters()
    except Exception:
        logger.exception("Clustering job failed")


def start_consumer_thread() -> threading.Thread:
    # Keeping the consumer in a sibling thread mirrors the plan's "consumer + scheduler" single service setup.
    thread = threading.Thread(target=consume_forever, daemon=True, name="kafka-consumer")
    thread.start()
    return thread


def build_scheduler() -> BlockingScheduler:
    scheduler = BlockingScheduler()
    scheduler.add_job(run_embedding_job, CronTrigger.from_crontab(os.getenv("EMBED_RUN_CRON", "*/30 * * * *")))
    scheduler.add_job(run_clustering_job, CronTrigger.from_crontab(os.getenv("CLUSTER_RUN_CRON", "0 2 * * *")))
    return scheduler


def main() -> None:
    init_db()
    start_consumer_thread()
    scheduler = build_scheduler()

    # Triggering one embed pass on startup shortens the time-to-demo when new fixture data is seeded locally.
    run_embedding_job()

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        time.sleep(0.2)


if __name__ == "__main__":
    main()
