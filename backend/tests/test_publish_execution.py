from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.models.entities import JobStatus, Platform, PostStatus
from app.services import publishing
from app.services.publishers import PublishResult, PublisherError


class FakeResult:
    def __init__(self, values):
        self.values = values

    def all(self):
        return self.values


class FakeSession:
    def __init__(self, scalar_results, jobs):
        self.scalar_results = list(scalar_results)
        self.jobs = jobs
        self.added = []
        self.commits = 0
        self.rollbacks = 0
        self.refreshed = []

    def scalar(self, statement):
        assert self.scalar_results, "Unexpected scalar query"
        return self.scalar_results.pop(0)

    def scalars(self, statement):
        return FakeResult(self.jobs)

    def add(self, value):
        self.added.append(value)

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def refresh(self, value):
        self.refreshed.append(value)


def make_records(status=JobStatus.PENDING):
    version_id = uuid4()
    version = SimpleNamespace(
        id=version_id,
        post_id=uuid4(),
        caption="Execution test caption",
        version_number=1,
    )
    post = SimpleNamespace(status=PostStatus.APPROVED)
    job = SimpleNamespace(
        id=uuid4(),
        post_version_id=version_id,
        platform=Platform.FACEBOOK,
        status=status,
        attempts=3 if status == JobStatus.FAILED else (1 if status == JobStatus.SUCCEEDED else 0),
        retry_cycle_attempts=3 if status == JobStatus.FAILED else 0,
        idempotency_key="postgate:test-job",
        next_run_at=None,
        dispatched_at=None,
        external_post_id=None,
        last_error=None,
    )
    return job, version, post


def test_successful_execution_persists_attempt_and_publishes(monkeypatch):
    job, version, post = make_records()
    session = FakeSession(
        [job, version, post, version, post],
        [job],
    )

    monkeypatch.setattr(
        publishing,
        "ensure_version_is_approved",
        lambda db, version_id: version,
    )

    result = PublishResult(
        external_post_id="mock_facebook_test123",
        platform=Platform.FACEBOOK,
        status="published",
        metadata={"mock": True},
    )
    publisher = SimpleNamespace(publish=lambda item: result)

    monkeypatch.setattr(
        "app.services.publishers.get_publisher",
        lambda platform: publisher,
    )

    returned = publishing.process_publish_job(session, job.id)

    assert returned.status == JobStatus.SUCCEEDED
    assert returned.external_post_id == result.external_post_id
    assert returned.attempts == 1
    assert post.status == PostStatus.PUBLISHED
    assert len(session.added) == 1

    attempt = session.added[0]
    assert attempt.job_id == job.id
    assert attempt.attempt_number == 1
    assert attempt.status == JobStatus.SUCCEEDED
    assert attempt.finished_at is not None
    assert attempt.response_metadata == {"mock": True}


def test_publisher_failure_records_failed_attempt(monkeypatch):
    job, version, post = make_records()
    attempt = SimpleNamespace(
        job_id=job.id,
        attempt_number=1,
        status=JobStatus.PROCESSING,
        finished_at=None,
        error_message=None,
        response_metadata={},
    )
    session = FakeSession(
        [job, version, post, job, attempt, version, post],
        [job],
    )

    monkeypatch.setattr(
        publishing,
        "ensure_version_is_approved",
        lambda db, version_id: version,
    )

    def fail_publish(item):
        raise PublisherError("Simulated provider failure")

    monkeypatch.setattr(
        "app.services.publishers.get_publisher",
        lambda platform: SimpleNamespace(publish=fail_publish),
    )

    returned = publishing.process_publish_job(session, job.id)

    assert returned.status == JobStatus.PENDING
    assert returned.attempts == 1
    assert returned.last_error == "Simulated provider failure"
    assert returned.next_run_at is not None
    assert attempt.status == JobStatus.FAILED
    assert 4 <= (returned.next_run_at - attempt.finished_at).total_seconds() <= 5
    assert attempt.status == JobStatus.FAILED
    assert attempt.error_message == "Simulated provider failure"
    assert attempt.finished_at is not None
    assert attempt.response_metadata["error_type"] == "PublisherError"
    assert post.status == PostStatus.PUBLISHING


def test_revoked_approval_blocks_before_attempt(monkeypatch):
    job, version, post = make_records()
    session = FakeSession([job, version, post], [job])
    job.dispatched_at = "active-dispatch-lease"
    job.next_run_at = "scheduled-retry"

    def reject_approval(db, version_id):
        raise publishing.VersionNotApprovedError("Approval was revoked")

    monkeypatch.setattr(
        publishing,
        "ensure_version_is_approved",
        reject_approval,
    )

    returned = publishing.process_publish_job(session, job.id)

    assert returned is job
    assert job.status == JobStatus.CANCELLED
    assert job.attempts == 0
    assert job.dispatched_at is None
    assert job.next_run_at is None
    assert job.last_error == "Approval was revoked"
    assert session.added == []
    assert session.commits == 1
    assert session.rollbacks == 0


def test_succeeded_job_is_idempotent(monkeypatch):
    job, version, post = make_records(JobStatus.SUCCEEDED)
    job.external_post_id = "mock_facebook_existing"
    session = FakeSession([job], [job])

    def unexpected_publisher(platform):
        raise AssertionError("Publisher must not be called again")

    monkeypatch.setattr(
        "app.services.publishers.get_publisher",
        unexpected_publisher,
    )

    returned = publishing.process_publish_job(session, job.id)

    assert returned is job
    assert returned.external_post_id == "mock_facebook_existing"
    assert returned.attempts == 1
    assert session.added == []
    assert session.commits == 0



@pytest.mark.parametrize(
    ("attempt_number", "expected_delay"),
    [(1, 5), (2, 15)],
)
def test_failed_attempt_schedules_correct_retry_delay(
    monkeypatch,
    attempt_number,
    expected_delay,
):
    from datetime import datetime, timezone

    job, version, post = make_records()
    job.attempts = attempt_number - 1
    job.retry_cycle_attempts = attempt_number - 1
    attempt = SimpleNamespace(
        job_id=job.id,
        attempt_number=attempt_number,
        status=JobStatus.PROCESSING,
        finished_at=None,
        error_message=None,
        response_metadata={},
    )
    session = FakeSession(
        [job, version, post, job, attempt, version, post],
        [job],
    )

    monkeypatch.setattr(
        publishing,
        "ensure_version_is_approved",
        lambda db, version_id: version,
    )

    def fail_publish(item):
        raise PublisherError("Retry test failure")

    monkeypatch.setattr(
        "app.services.publishers.get_publisher",
        lambda platform: SimpleNamespace(publish=fail_publish),
    )

    returned = publishing.process_publish_job(session, job.id)

    assert returned.attempts == attempt_number
    assert returned.status == JobStatus.PENDING
    assert attempt.status == JobStatus.FAILED
    assert attempt.finished_at is not None
    assert returned.next_run_at is not None

    actual_delay = (
        returned.next_run_at - attempt.finished_at
    ).total_seconds()

    assert expected_delay - 0.1 <= actual_delay <= expected_delay + 0.1
    assert post.status == PostStatus.PUBLISHING


def test_third_failed_attempt_is_terminal(monkeypatch):
    job, version, post = make_records()
    job.attempts = 2
    job.retry_cycle_attempts = 2

    attempt = SimpleNamespace(
        job_id=job.id,
        attempt_number=3,
        status=JobStatus.PROCESSING,
        finished_at=None,
        error_message=None,
        response_metadata={},
    )

    session = FakeSession(
        [job, version, post, job, attempt, version, post],
        [job],
    )

    monkeypatch.setattr(
        publishing,
        "ensure_version_is_approved",
        lambda db, version_id: version,
    )

    def fail_publish(item):
        raise PublisherError("Final retry failure")

    monkeypatch.setattr(
        "app.services.publishers.get_publisher",
        lambda platform: SimpleNamespace(publish=fail_publish),
    )

    returned = publishing.process_publish_job(session, job.id)

    assert returned.attempts == 3
    assert returned.status == JobStatus.FAILED
    assert returned.next_run_at is None
    assert attempt.status == JobStatus.FAILED
    assert attempt.finished_at is not None
    assert post.status == PostStatus.FAILED



def test_manual_retry_reuses_failed_job_and_preserves_attempt_history(monkeypatch):
    job, version, post = make_records(JobStatus.FAILED)
    original_id = job.id
    original_key = job.idempotency_key
    original_attempts = job.attempts

    session = FakeSession([job, version, post], [job])

    monkeypatch.setattr(
        publishing,
        "ensure_version_is_approved",
        lambda db, version_id: version,
    )

    returned = publishing.retry_publish_job(session, job.id)

    assert returned is job
    assert returned.id == original_id
    assert returned.idempotency_key == original_key
    assert returned.status == JobStatus.PENDING
    assert returned.attempts == original_attempts
    assert returned.retry_cycle_attempts == 0
    assert returned.next_run_at is not None
    assert returned.dispatched_at is None
    assert returned.last_error is None
    assert post.status == PostStatus.PUBLISHING
    assert session.commits == 1
    assert session.rollbacks == 0


@pytest.mark.parametrize(
    "status",
    [JobStatus.PENDING, JobStatus.PROCESSING, JobStatus.SUCCEEDED, JobStatus.CANCELLED],
)
def test_manual_retry_rejects_non_failed_jobs(status):
    job, _, _ = make_records(status)
    session = FakeSession([job], [job])

    with pytest.raises(publishing.PublishJobNotRetryableError):
        publishing.retry_publish_job(session, job.id)

    assert session.commits == 0
    assert session.rollbacks == 1
