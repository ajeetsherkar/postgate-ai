from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import Approval, ApprovalStatus, PostVersion


class PublishVersionNotFoundError(Exception):
    pass


class VersionNotApprovedError(Exception):
    pass


def ensure_version_is_approved(db: Session, post_version_id: UUID) -> PostVersion:
    version = db.scalar(
        select(PostVersion).where(PostVersion.id == post_version_id)
    )

    if version is None:
        raise PublishVersionNotFoundError("Post version was not found")

    latest_decision = db.scalar(
        select(Approval.status)
        .where(Approval.post_version_id == post_version_id)
        .order_by(Approval.created_at.desc(), Approval.id.desc())
        .limit(1)
    )

    if latest_decision != ApprovalStatus.APPROVED:
        raise VersionNotApprovedError(
            "This exact post version must be approved before publishing"
        )

    return version


from datetime import datetime, timedelta, timezone
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.models.entities import (
    JobStatus,
    Platform,
    Post,
    PostStatus,
    PublishJob,
)


class InvalidPublishPlatformsError(Exception):
    pass


class PublishQueueError(Exception):
    pass


def create_immediate_publish_jobs(db: Session, request):
    try:
        version = db.scalar(
            select(PostVersion)
            .where(PostVersion.id == request.post_version_id)
            .with_for_update()
        )

        if version is None:
            raise PublishVersionNotFoundError("Post version was not found")

        ensure_version_is_approved(db, request.post_version_id)

        post = db.scalar(
            select(Post)
            .where(Post.id == version.post_id)
            .with_for_update()
        )

        if post is None:
            raise PublishVersionNotFoundError("Parent post was not found")

        requested_platforms = list(dict.fromkeys(request.platforms))
        if len(requested_platforms) != len(request.platforms):
            raise InvalidPublishPlatformsError(
                "Duplicate platforms are not allowed in one request"
            )

        allowed_platforms = {
            Platform(value) for value in version.platforms
        }

        unsupported = set(requested_platforms) - allowed_platforms
        if unsupported:
            raise InvalidPublishPlatformsError(
                "Requested platform is not enabled for this post version"
            )

        now = datetime.now(timezone.utc)

        for platform in requested_platforms:
            key = f"postgate:{version.id}:{platform.value}"

            statement = (
                pg_insert(PublishJob)
                .values(
                    post_version_id=version.id,
                    platform=platform,
                    status=JobStatus.PENDING,
                    scheduled_at=None,
                    next_run_at=now,
                    attempts=0,
                    idempotency_key=key,
                )
                .on_conflict_do_nothing(
                    constraint="uq_publish_version_platform"
                )
            )
            db.execute(statement)

        jobs = db.scalars(
            select(PublishJob)
            .where(
                PublishJob.post_version_id == version.id,
                PublishJob.platform.in_(requested_platforms),
            )
            .order_by(PublishJob.platform.asc())
        ).all()

        if len(jobs) != len(requested_platforms):
            raise PublishQueueError(
                "Unable to create or retrieve all publishing jobs"
            )

        if any(job.status in (JobStatus.PENDING, JobStatus.PROCESSING)
               for job in jobs):
            post.status = PostStatus.PUBLISHING

        db.commit()

        for job in jobs:
            db.refresh(job)

        return jobs

    except Exception:
        db.rollback()
        raise



class PublishJobNotFoundError(Exception):
    pass


class PublishJobExecutionError(Exception):
    pass


class PublishJobNotRetryableError(Exception):
    pass


def retry_publish_job(db: Session, job_id: UUID):
    from datetime import datetime, timezone

    from app.models.entities import PublishJob

    try:
        job = db.scalar(
            select(PublishJob)
            .where(PublishJob.id == job_id)
            .with_for_update()
        )

        if job is None:
            raise PublishJobNotFoundError("Publishing job was not found")

        if job.status != JobStatus.FAILED:
            raise PublishJobNotRetryableError(
                f"Only failed jobs can be manually retried; current status: {job.status.value}"
            )

        version = db.scalar(
            select(PostVersion).where(PostVersion.id == job.post_version_id)
        )

        if version is None:
            raise PublishVersionNotFoundError(
                "Post version for this job was not found"
            )

        ensure_version_is_approved(db, version.id)

        post = db.scalar(
            select(Post)
            .where(Post.id == version.post_id)
            .with_for_update()
        )

        if post is None:
            raise PublishVersionNotFoundError("Parent post was not found")

        job.status = JobStatus.PENDING
        job.retry_cycle_attempts = 0
        job.next_run_at = datetime.now(timezone.utc)
        job.dispatched_at = None
        job.last_error = None
        post.status = PostStatus.PUBLISHING

        db.commit()
        db.refresh(job)
        return job

    except Exception:
        db.rollback()
        raise


def process_publish_job(db: Session, job_id: UUID):
    from datetime import datetime, timezone

    from app.models.entities import JobAttempt, PublishJob
    from app.services.publishers import get_publisher

    try:
        job = db.scalar(
            select(PublishJob)
            .where(PublishJob.id == job_id)
            .with_for_update()
        )

        if job is None:
            raise PublishJobNotFoundError("Publishing job was not found")

        if job.status == JobStatus.SUCCEEDED:
            return job

        if job.status != JobStatus.PENDING:
            raise PublishJobExecutionError(
                f"Cannot execute a job with status: {job.status.value}"
            )

        version = db.scalar(
            select(PostVersion).where(
                PostVersion.id == job.post_version_id
            )
        )

        if version is None:
            raise PublishJobExecutionError(
                "Post version for this job was not found"
            )

        post = db.scalar(
            select(Post)
            .where(Post.id == version.post_id)
            .with_for_update()
        )

        if post is None:
            raise PublishJobExecutionError(
                "Parent post for this job was not found"
            )

        try:
            ensure_version_is_approved(db, version.id)
        except VersionNotApprovedError as exc:
            job.status = JobStatus.CANCELLED
            job.next_run_at = None
            job.dispatched_at = None
            job.last_error = str(exc)
            db.commit()
            return job

        job.attempts += 1
        job.retry_cycle_attempts += 1
        job.status = JobStatus.PROCESSING
        job.dispatched_at = None
        job.last_error = None
        post.status = PostStatus.PUBLISHING

        attempt = JobAttempt(
            job_id=job.id,
            attempt_number=job.attempts,
            status=JobStatus.PROCESSING,
            response_metadata={},
        )
        db.add(attempt)
        db.commit()

    except Exception:
        db.rollback()
        raise

    try:
        publisher = get_publisher(job.platform)
        result = publisher.publish(version)

        if result.platform != job.platform:
            raise PublishJobExecutionError(
                "Publisher returned an unexpected platform"
            )

        if not result.external_post_id:
            raise PublishJobExecutionError(
                "Publisher returned an empty external post ID"
            )

        job.external_post_id = result.external_post_id
        job.status = JobStatus.SUCCEEDED
        job.last_error = None
        job.next_run_at = None

        attempt.status = JobStatus.SUCCEEDED
        attempt.finished_at = datetime.now(timezone.utc)
        attempt.response_metadata = result.metadata

    except Exception as exc:
        db.rollback()

        job = db.scalar(
            select(PublishJob)
            .where(PublishJob.id == job_id)
            .with_for_update()
        )
        if job is None:
            raise PublishJobNotFoundError(
                "Publishing job disappeared during execution"
            ) from exc

        attempt = db.scalar(
            select(JobAttempt).where(
                JobAttempt.job_id == job.id,
                JobAttempt.attempt_number == job.attempts,
            )
        )
        if attempt is None:
            raise PublishJobExecutionError(
                "Publishing attempt record was not found"
            ) from exc

        now = datetime.now(timezone.utc)
        job.last_error = str(exc)

        attempt.status = JobStatus.FAILED
        attempt.finished_at = now
        attempt.error_message = str(exc)
        attempt.response_metadata = {
            "error_type": type(exc).__name__
        }

        retry_delays = {
            1: 5,
            2: 15,
        }

        retry_delay = retry_delays.get(job.retry_cycle_attempts)

        if retry_delay is not None:
            job.status = JobStatus.PENDING
            job.next_run_at = now + timedelta(seconds=retry_delay)
        else:
            job.status = JobStatus.FAILED
            job.next_run_at = None

    try:
        version = db.scalar(
            select(PostVersion).where(
                PostVersion.id == job.post_version_id
            )
        )
        post = db.scalar(
            select(Post)
            .where(Post.id == version.post_id)
            .with_for_update()
        )

        all_jobs = db.scalars(
            select(PublishJob).where(
                PublishJob.post_version_id == version.id
            )
        ).all()

        statuses = {item.status for item in all_jobs}

        if JobStatus.PENDING in statuses or JobStatus.PROCESSING in statuses:
            post.status = PostStatus.PUBLISHING
        elif JobStatus.FAILED in statuses:
            post.status = PostStatus.FAILED
        elif statuses and statuses == {JobStatus.SUCCEEDED}:
            post.status = PostStatus.PUBLISHED

        db.commit()
        db.refresh(job)
        return job

    except Exception:
        db.rollback()
        raise


class InvalidScheduleTimeError(Exception):
    pass


def create_scheduled_publish_jobs(db: Session, request):
    try:
        scheduled_at = request.scheduled_at

        if scheduled_at.tzinfo is None or scheduled_at.utcoffset() is None:
            raise InvalidScheduleTimeError(
                "Scheduled time must include a timezone"
            )

        scheduled_at = scheduled_at.astimezone(timezone.utc)
        now = datetime.now(timezone.utc)

        if scheduled_at <= now:
            raise InvalidScheduleTimeError(
                "Scheduled time must be in the future"
            )

        version = db.scalar(
            select(PostVersion)
            .where(PostVersion.id == request.post_version_id)
            .with_for_update()
        )

        if version is None:
            raise PublishVersionNotFoundError("Post version was not found")

        ensure_version_is_approved(db, request.post_version_id)

        post = db.scalar(
            select(Post)
            .where(Post.id == version.post_id)
            .with_for_update()
        )

        if post is None:
            raise PublishVersionNotFoundError("Parent post was not found")

        requested_platforms = list(dict.fromkeys(request.platforms))
        if len(requested_platforms) != len(request.platforms):
            raise InvalidPublishPlatformsError(
                "Duplicate platforms are not allowed in one request"
            )

        allowed_platforms = {
            Platform(value) for value in version.platforms
        }
        unsupported = set(requested_platforms) - allowed_platforms

        if unsupported:
            raise InvalidPublishPlatformsError(
                "Requested platform is not enabled for this post version"
            )

        for platform in requested_platforms:
            key = f"postgate:{version.id}:{platform.value}"

            statement = (
                pg_insert(PublishJob)
                .values(
                    post_version_id=version.id,
                    platform=platform,
                    status=JobStatus.PENDING,
                    scheduled_at=scheduled_at,
                    next_run_at=scheduled_at,
                    attempts=0,
                    idempotency_key=key,
                )
                .on_conflict_do_nothing(
                    constraint="uq_publish_version_platform"
                )
            )
            db.execute(statement)

        jobs = db.scalars(
            select(PublishJob)
            .where(
                PublishJob.post_version_id == version.id,
                PublishJob.platform.in_(requested_platforms),
            )
            .order_by(PublishJob.platform.asc())
        ).all()

        if len(jobs) != len(requested_platforms):
            raise PublishQueueError(
                "Unable to create or retrieve all scheduled jobs"
            )

        for job in jobs:
            if (
                job.status != JobStatus.PENDING
                or job.scheduled_at is None
                or job.scheduled_at != scheduled_at
            ):
                raise PublishQueueError(
                    "A job already exists for this version and platform "
                    "with a different schedule or status"
                )

        post.status = PostStatus.SCHEDULED
        db.commit()

        for job in jobs:
            db.refresh(job)

        return jobs

    except Exception:
        db.rollback()
        raise
