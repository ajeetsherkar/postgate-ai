from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.models.entities import JobStatus, Platform, PostStatus
from app.schemas.publishing import ScheduleRequest
from app.services import publishing


class FakeResult:
    def __init__(self, values):
        self.values = values

    def all(self):
        return self.values


class FakeSession:
    def __init__(self, version=None, post=None, jobs=None):
        self.scalar_results = [version, post]
        self.jobs = jobs or []
        self.executed = []
        self.committed = False
        self.rolled_back = False
        self.refreshed = []

    def scalar(self, statement):
        assert self.scalar_results
        return self.scalar_results.pop(0)

    def execute(self, statement):
        self.executed.append(statement)

    def scalars(self, statement):
        return FakeResult(self.jobs)

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def refresh(self, value):
        self.refreshed.append(value)


def make_records(platforms=None):
    version = SimpleNamespace(
        id=uuid4(),
        post_id=uuid4(),
        platforms=platforms or ["facebook", "instagram"],
    )
    post = SimpleNamespace(status=PostStatus.APPROVED)
    return version, post


def make_request(version, scheduled_at=None, platforms=None):
    return ScheduleRequest(
        post_version_id=version.id,
        platforms=platforms or [Platform.FACEBOOK, Platform.INSTAGRAM],
        scheduled_at=scheduled_at or datetime.now(timezone.utc) + timedelta(hours=1),
    )


def allow_approval(monkeypatch):
    monkeypatch.setattr(
        publishing,
        "ensure_version_is_approved",
        lambda db, version_id: True,
    )


def test_future_schedule_creates_one_job_per_platform(monkeypatch):
    version, post = make_records()
    scheduled_at = datetime.now(timezone.utc) + timedelta(hours=2)
    jobs = [
        SimpleNamespace(
            id=uuid4(),
            post_version_id=version.id,
            platform=Platform.FACEBOOK,
            status=JobStatus.PENDING,
            scheduled_at=scheduled_at,
        ),
        SimpleNamespace(
            id=uuid4(),
            post_version_id=version.id,
            platform=Platform.INSTAGRAM,
            status=JobStatus.PENDING,
            scheduled_at=scheduled_at,
        ),
    ]
    session = FakeSession(version, post, jobs)
    allow_approval(monkeypatch)

    result = publishing.create_scheduled_publish_jobs(
        session,
        make_request(version, scheduled_at),
    )

    assert result == jobs
    assert len(session.executed) == 2
    assert post.status == PostStatus.SCHEDULED
    assert session.committed is True
    assert session.rolled_back is False
    assert len(session.refreshed) == 2


def test_naive_schedule_time_is_rejected_by_service(monkeypatch):
    version, post = make_records()
    session = FakeSession(version, post)
    allow_approval(monkeypatch)

    request = SimpleNamespace(
        post_version_id=version.id,
        platforms=[Platform.FACEBOOK],
        scheduled_at=datetime.now() + timedelta(hours=1),
    )

    with pytest.raises(publishing.InvalidScheduleTimeError):
        publishing.create_scheduled_publish_jobs(session, request)

    assert session.executed == []
    assert session.rolled_back is True
    assert session.committed is False


def test_schema_rejects_timezone_naive_datetime():
    from pydantic import ValidationError

    with pytest.raises(ValidationError, match="must include a timezone offset"):
        ScheduleRequest(
            post_version_id=uuid4(),
            platforms=[Platform.FACEBOOK],
            scheduled_at=datetime.now() + timedelta(hours=1),
        )


def test_schema_accepts_timezone_aware_datetime():
    request = ScheduleRequest(
        post_version_id=uuid4(),
        platforms=[Platform.FACEBOOK],
        scheduled_at=datetime.now(timezone.utc) + timedelta(hours=1),
    )
    assert request.scheduled_at.tzinfo is not None


def test_past_schedule_time_is_rejected(monkeypatch):
    version, post = make_records()
    session = FakeSession(version, post)
    allow_approval(monkeypatch)

    request = make_request(
        version,
        datetime.now(timezone.utc) - timedelta(minutes=1),
    )

    with pytest.raises(publishing.InvalidScheduleTimeError):
        publishing.create_scheduled_publish_jobs(session, request)

    assert session.executed == []
    assert session.rolled_back is True


def test_unapproved_version_cannot_be_scheduled(monkeypatch):
    version, post = make_records()
    session = FakeSession(version, post)

    def reject_approval(db, version_id):
        raise publishing.VersionNotApprovedError("Version is not approved")

    monkeypatch.setattr(
        publishing,
        "ensure_version_is_approved",
        reject_approval,
    )

    with pytest.raises(publishing.VersionNotApprovedError):
        publishing.create_scheduled_publish_jobs(
            session,
            make_request(version),
        )

    assert session.executed == []
    assert session.rolled_back is True


def test_duplicate_platforms_are_rejected(monkeypatch):
    version, post = make_records()
    session = FakeSession(version, post)
    allow_approval(monkeypatch)

    with pytest.raises(publishing.InvalidPublishPlatformsError):
        publishing.create_scheduled_publish_jobs(
            session,
            make_request(
                version,
                platforms=[Platform.FACEBOOK, Platform.FACEBOOK],
            ),
        )

    assert session.executed == []
    assert session.rolled_back is True


def test_platform_not_enabled_for_version_is_rejected(monkeypatch):
    version, post = make_records(["facebook"])
    session = FakeSession(version, post)
    allow_approval(monkeypatch)

    with pytest.raises(publishing.InvalidPublishPlatformsError):
        publishing.create_scheduled_publish_jobs(
            session,
            make_request(version, platforms=[Platform.INSTAGRAM]),
        )

    assert session.executed == []
    assert session.rolled_back is True


def test_scheduled_insert_uses_unique_constraint(monkeypatch):
    from sqlalchemy.dialects import postgresql

    version, post = make_records()
    scheduled_at = datetime.now(timezone.utc) + timedelta(hours=1)
    jobs = [
        SimpleNamespace(
            id=uuid4(),
            post_version_id=version.id,
            platform=Platform.FACEBOOK,
            status=JobStatus.PENDING,
            scheduled_at=scheduled_at,
        )
    ]
    session = FakeSession(version, post, jobs)
    allow_approval(monkeypatch)

    publishing.create_scheduled_publish_jobs(
        session,
        make_request(version, scheduled_at, [Platform.FACEBOOK]),
    )

    compiled = str(
        session.executed[0].compile(dialect=postgresql.dialect())
    )
    assert "ON CONFLICT ON CONSTRAINT uq_publish_version_platform DO NOTHING" in compiled


def test_existing_job_with_different_schedule_is_rejected(monkeypatch):
    version, post = make_records()
    requested_time = datetime.now(timezone.utc) + timedelta(hours=2)
    existing_time = requested_time + timedelta(hours=1)
    jobs = [
        SimpleNamespace(
            id=uuid4(),
            post_version_id=version.id,
            platform=Platform.FACEBOOK,
            status=JobStatus.PENDING,
            scheduled_at=existing_time,
        )
    ]
    session = FakeSession(version, post, jobs)
    allow_approval(monkeypatch)

    with pytest.raises(publishing.PublishQueueError, match="different schedule"):
        publishing.create_scheduled_publish_jobs(
            session,
            make_request(version, requested_time, [Platform.FACEBOOK]),
        )

    assert session.committed is False
    assert session.rolled_back is True


def test_existing_completed_job_cannot_be_rescheduled(monkeypatch):
    version, post = make_records()
    requested_time = datetime.now(timezone.utc) + timedelta(hours=2)
    jobs = [
        SimpleNamespace(
            id=uuid4(),
            post_version_id=version.id,
            platform=Platform.FACEBOOK,
            status=JobStatus.SUCCEEDED,
            scheduled_at=requested_time,
        )
    ]
    session = FakeSession(version, post, jobs)
    allow_approval(monkeypatch)

    with pytest.raises(publishing.PublishQueueError, match="different schedule or status"):
        publishing.create_scheduled_publish_jobs(
            session,
            make_request(version, requested_time, [Platform.FACEBOOK]),
        )

    assert session.committed is False
    assert session.rolled_back is True
