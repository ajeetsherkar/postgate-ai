import logging
import os
from uuid import uuid4

from redis import Redis
from rq import Worker

from app.services.dispatcher import QUEUE_NAME


def run_worker() -> None:
    redis_url = os.getenv("REDIS_URL")

    if not redis_url:
        raise RuntimeError("REDIS_URL environment variable is required")

    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    connection = Redis.from_url(redis_url)
    connection.ping()

    worker = Worker(
        [QUEUE_NAME],
        connection=connection,
        name=os.getenv("RQ_WORKER_NAME") or f"postgate-publishing-worker-{uuid4().hex[:12]}",
    )

    logging.info("Starting PostGate RQ worker.")
    logging.info("Queue: %s", QUEUE_NAME)

    worker.work(with_scheduler=False)


if __name__ == "__main__":
    run_worker()
