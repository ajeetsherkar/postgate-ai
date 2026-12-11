from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.models.entities import JobStatus, Platform, PostStatus
from app.schemas.publishing import PublishRequest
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
        assert self.scalar_results, "Unexpected scalar query"
        return self.scalar_results.pop(0)

    def execute(self, statement):
        self.executed.append(statement)

    def scalars(self, statement):
        return FakeResult(self.jobs)

    def commit(self):
        self.committed = True

    def refresh(self, value):
        self.refreshed.append(value)

    def rollback(self):
        self.rolled_back = True


def make_version(platforms=None):
    return SimpleNamespace(
        id=uuid4(),
        post_id=uuid4(),
        platforms=platforms or ["facebook", "instagram"],
    )


def make_post():
    return SimpleNamespace(id=uuid4(), status=PostStatus.APPROVED)


def make_job(version_id, platform, status=JobStatus.PENDING):
    return SimpleNamespace(
        id=uuid4(),
        post_version_id=version_id,
        platform=platform,
        status=status,
    )


def make_request(version, platforms=None):
    return PublishRequest(
        post_version_id=version.id,
        platforms=platforms or [Platform.FACEBOOK, Platform.INSTAGRAM],
    )


def allow_approval(monkeypatch):
    monkeypatch.setattr(
        publishing,
        "ensure_version_is_approved",
        lambda db, version_id: True,
    )


def test_approved_version_creates_one_job_per_requested_platform(monkeypatch):
    version = make_version()
    post = make_post()
    jobs = [
        make_job(version.id, Platform.FACEBOOK),
        make_job(version.id, Platform.INSTAGRAM),
    ]
    session = FakeSession(version, post, jobs)
    allow_approval(monkeypatch)

    result = publishing.create_immediate_publish_jobs(
        session,
        make_request(version),
    )

    assert result == jobs
    assert len(session.executed) == 2
    assert len(session.refreshed) == 2
    assert post.status == PostStatus.PUBLISHING
    assert session.committed is True
    assert session.rolled_back is False


def test_unapproved_exact_version_is_blocked_and_rolled_back(monkeypatch):
    version = make_version()
    post = make_post()
    session = FakeSession(version, post)

    def reject_approval(db, version_id):
        raise publishing.VersionNotApprovedError("Version is not approved")

    monkeypatch.setattr(publishing, "ensure_version_is_approved", reject_approval)

    with pytest.raises(publishing.VersionNotApprovedError):
        publishing.create_immediate_publish_jobs(session, make_request(version))

    assert session.executed == []
    assert session.committed is False
    assert session.rolled_back is True


def test_missing_version_is_blocked_and_rolled_back():
    session = FakeSession(version=None, post=None)

    with pytest.raises(publishing.PublishVersionNotFoundError):
        publishing.create_immediate_publish_jobs(
            session,
            PublishRequest(
                post_version_id=uuid4(),
                platforms=[Platform.FACEBOOK],
            ),
        )

    assert session.executed == []
    assert session.committed is False
    assert session.rolled_back is True


def test_duplicate_platforms_in_one_request_are_rejected(monkeypatch):
    version = make_version()
    post = make_post()
    session = FakeSession(version, post)
    allow_approval(monkeypatch)

    request = make_request(
        version,
        [Platform.FACEBOOK, Platform.FACEBOOK],
    )

    with pytest.raises(publishing.InvalidPublishPlatformsError):
        publishing.create_immediate_publish_jobs(session, request)

    assert session.executed == []
    assert session.committed is False
    assert session.rolled_back is True


def test_platform_not_enabled_for_version_is_rejected(monkeypatch):
    version = make_version(platforms=["facebook"])
    post = make_post()
    session = FakeSession(version, post)
    allow_approval(monkeypatch)

    with pytest.raises(publishing.InvalidPublishPlatformsError):
        publishing.create_immediate_publish_jobs(
            session,
            make_request(version, [Platform.INSTAGRAM]),
        )

    assert session.executed == []
    assert session.committed is False
    assert session.rolled_back is True


def test_insert_uses_database_unique_constraint_for_idempotency(monkeypatch):
    from sqlalchemy.dialects import postgresql

    version = make_version()
    post = make_post()
    jobs = [make_job(version.id, Platform.FACEBOOK)]
    session = FakeSession(version, post, jobs)
    allow_approval(monkeypatch)

    publishing.create_immediate_publish_jobs(
        session,
        make_request(version, [Platform.FACEBOOK]),
    )

    compiled = str(
        session.executed[0].compile(dialect=postgresql.dialect())
    )

    assert (
        "ON CONFLICT ON CONSTRAINT uq_publish_version_platform DO NOTHING"
        in compiled
    )
