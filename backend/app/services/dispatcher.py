import os
from datetime import datetime, timedelta, timezone

from redis import Redis
from rq import Queue
from rq.exceptions import DuplicateJobError
from sqlalchemy import or_, select
from app.models.entities import JobAttempt, Post, PostStatus, PostVersion

from app.core.database import SessionLocal
from app.models.entities import JobStatus, PublishJob


QUEUE_NAME = "postgate-publishing"
DISPATCH_LEASE_SECONDS = 60
DEFAULT_BATCH_SIZE = 20
WORKER_TIMEOUT_SECONDS = 300
STALE_PROCESSING_SECONDS = 360
MAX_PUBLISH_ATTEMPTS = 3
RETRY_DELAYS_SECONDS = {1: 5, 2: 15}


def get_queue() -> Queue:
    redis_url = os.getenv("REDIS_URL")
    if not redis_url:
        raise RuntimeError("REDIS_URL environment variable is required")

    connection = Redis.from_url(redis_url)
    return Queue(QUEUE_NAME, connection=connection)


def dispatch_due_jobs(
    batch_size: int = DEFAULT_BATCH_SIZE,
    now: datetime | None = None,
) -> int:
    if batch_size < 1 or batch_size > 500:
        raise ValueError("batch_size must be between 1 and 500")

    current_time = now or datetime.now(timezone.utc)
    lease_expiry = current_time - timedelta(
        seconds=DISPATCH_LEASE_SECONDS
    )

    db = SessionLocal()
    dispatched_count = 0

    try:
        statement = (
            select(PublishJob)
            .where(
                PublishJob.status == JobStatus.PENDING,
                PublishJob.next_run_at.is_not(None),
                PublishJob.next_run_at <= current_time,
                or_(
                    PublishJob.dispatched_at.is_(None),
                    PublishJob.dispatched_at <= lease_expiry,
                ),
            )
            .order_by(PublishJob.next_run_at, PublishJob.created_at)
            .limit(batch_size)
            .with_for_update(skip_locked=True)
        )

        jobs = db.scalars(statement).all()

        if not jobs:
            db.rollback()
            return 0

        queue = get_queue()

        for job in jobs:
            stable_job_id = f"postgate-publish-{job.id}-attempt-{job.attempts + 1}"

            try:
                queue.enqueue_call(
                    func="app.workers.publishing.execute_publish_job",
                    args=(str(job.id),),
                    job_id=stable_job_id,
                    unique=True,
                    result_ttl=86400,
                    failure_ttl=604800,
                    timeout=WORKER_TIMEOUT_SECONDS,
                )
            except DuplicateJobError:
                pass

            job.dispatched_at = current_time
            dispatched_count += 1

        db.commit()
        return dispatched_count

    except Exception:
        db.rollback()
        raise
    finally:
        db.close()



def recover_stuck_processing_jobs(
    batch_size: int = DEFAULT_BATCH_SIZE,
    stale_after_seconds: int = STALE_PROCESSING_SECONDS,
    now: datetime | None = None,
) -> int:
    if batch_size < 1 or batch_size > 500:
        raise ValueError("batch_size must be between 1 and 500")
    if stale_after_seconds < 1:
        raise ValueError("stale_after_seconds must be positive")

    current_time = now or datetime.now(timezone.utc)
    stale_before = current_time - timedelta(seconds=stale_after_seconds)
    db = SessionLocal()
    recovered_count = 0

    try:
        statement = (
            select(PublishJob)
            .join(
                JobAttempt,
                (JobAttempt.job_id == PublishJob.id)
                & (JobAttempt.attempt_number == PublishJob.attempts),
            )
            .where(
                PublishJob.status == JobStatus.PROCESSING,
                JobAttempt.status == JobStatus.PROCESSING,
                JobAttempt.started_at <= stale_before,
            )
            .order_by(JobAttempt.started_at, PublishJob.created_at)
            .limit(batch_size)
            .with_for_update(of=PublishJob, skip_locked=True)
        )
        jobs = db.scalars(statement).all()

        for job in jobs:
            attempt = db.scalar(
                select(JobAttempt)
                .where(
                    JobAttempt.job_id == job.id,
                    JobAttempt.attempt_number == job.attempts,
                    JobAttempt.status == JobStatus.PROCESSING,
                )
                .with_for_update()
            )
            if attempt is None:
                continue

            error_message = (
                f"Worker interrupted: processing exceeded "
                f"{stale_after_seconds} seconds"
            )
            attempt.status = JobStatus.FAILED
            attempt.finished_at = current_time
            attempt.error_message = error_message
            attempt.response_metadata = {
                **(attempt.response_metadata or {}),
                "recovered": True,
                "recovery_reason": "stale_processing_timeout",
            }

            job.last_error = error_message
            job.dispatched_at = None

            retry_delay = RETRY_DELAYS_SECONDS.get(job.retry_cycle_attempts)
            if retry_delay is not None:
                job.status = JobStatus.PENDING
                job.next_run_at = current_time + timedelta(
                    seconds=retry_delay
                )
            else:
                job.status = JobStatus.FAILED
                job.next_run_at = None

            version = db.scalar(
                select(PostVersion).where(
                    PostVersion.id == job.post_version_id
                )
            )
            if version is None:
                raise RuntimeError(
                    f"Post version missing for recovered job {job.id}"
                )

            post = db.scalar(
                select(Post)
                .where(Post.id == version.post_id)
                .with_for_update()
            )
            if post is None:
                raise RuntimeError(
                    f"Parent post missing for recovered job {job.id}"
                )

            all_jobs = db.scalars(
                select(PublishJob).where(
                    PublishJob.post_version_id == version.id
                )
            ).all()
            statuses = {item.status for item in all_jobs}

            if (
                JobStatus.PENDING in statuses
                or JobStatus.PROCESSING in statuses
            ):
                post.status = PostStatus.PUBLISHING
            elif JobStatus.FAILED in statuses:
                post.status = PostStatus.FAILED
            elif statuses and statuses == {JobStatus.SUCCEEDED}:
                post.status = PostStatus.PUBLISHED

            recovered_count += 1

        if recovered_count:
            db.commit()
        else:
            db.rollback()

        return recovered_count

    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def run_dispatcher(
    poll_interval_seconds: int = 5,
    batch_size: int = DEFAULT_BATCH_SIZE,
) -> None:
    import time

    if poll_interval_seconds < 1:
        raise ValueError("poll_interval_seconds must be positive")

    while True:
        try:
            recover_stuck_processing_jobs(batch_size=batch_size)
            dispatch_due_jobs(batch_size=batch_size)
        except Exception:
            import logging
            logging.exception("Publishing dispatcher cycle failed")

        time.sleep(poll_interval_seconds)
