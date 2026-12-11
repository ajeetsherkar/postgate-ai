from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest
from rq.exceptions import DuplicateJobError

from app.models.entities import JobStatus

from app.services import dispatcher


class FakeResult:
    def __init__(self, jobs):
        self.jobs = jobs

    def all(self):
        return self.jobs


class FakeSession:
    def __init__(self, jobs):
        self.jobs = jobs
        self.committed = False
        self.rolled_back = False
        self.closed = False
        self.statement = None

    def scalars(self, statement):
        self.statement = statement
        return FakeResult(self.jobs)

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


class FakeQueue:
    def __init__(self, duplicate=False):
        self.calls = []
        self.duplicate = duplicate

    def enqueue_call(self, **kwargs):
        self.calls.append(kwargs)
        if self.duplicate:
            raise DuplicateJobError("Job already exists")
        return SimpleNamespace(id=kwargs["job_id"])


def make_job():
    return SimpleNamespace(
        id=uuid4(),
        attempts=0,
        retry_cycle_attempts=0,
        status=SimpleNamespace(value="pending"),
        next_run_at=datetime.now(timezone.utc),
        created_at=datetime.now(timezone.utc),
        dispatched_at=None,
    )


def test_dispatcher_enqueues_due_job_with_stable_id(monkeypatch):
    job = make_job()
    session = FakeSession([job])
    queue = FakeQueue()

    monkeypatch.setattr(dispatcher, "SessionLocal", lambda: session)
    monkeypatch.setattr(dispatcher, "get_queue", lambda: queue)

    now = datetime.now(timezone.utc)
    result = dispatcher.dispatch_due_jobs(now=now)

    assert result == 1
    assert len(queue.calls) == 1
    assert queue.calls[0]["job_id"] == f"postgate-publish-{job.id}-attempt-1"
    assert queue.calls[0]["unique"] is True
    assert queue.calls[0]["args"] == (str(job.id),)
    assert job.dispatched_at == now
    assert session.committed is True
    assert session.closed is True


def test_dispatcher_handles_duplicate_rq_job_id(monkeypatch):
    job = make_job()
    session = FakeSession([job])
    queue = FakeQueue(duplicate=True)

    monkeypatch.setattr(dispatcher, "SessionLocal", lambda: session)
    monkeypatch.setattr(dispatcher, "get_queue", lambda: queue)

    now = datetime.now(timezone.utc)
    result = dispatcher.dispatch_due_jobs(now=now)

    assert result == 1
    assert job.dispatched_at == now
    assert session.committed is True
    assert session.closed is True


def test_dispatcher_returns_zero_when_no_jobs_are_due(monkeypatch):
    session = FakeSession([])

    monkeypatch.setattr(dispatcher, "SessionLocal", lambda: session)

    def unexpected_queue():
        raise AssertionError("Queue must not be created without due jobs")

    monkeypatch.setattr(dispatcher, "get_queue", unexpected_queue)

    assert dispatcher.dispatch_due_jobs() == 0
    assert session.rolled_back is True
    assert session.closed is True


def test_dispatcher_rolls_back_and_closes_on_queue_error(monkeypatch):
    job = make_job()
    session = FakeSession([job])

    class BrokenQueue:
        def enqueue_call(self, **kwargs):
            raise ConnectionError("Redis unavailable")

    monkeypatch.setattr(dispatcher, "SessionLocal", lambda: session)
    monkeypatch.setattr(dispatcher, "get_queue", lambda: BrokenQueue())

    with pytest.raises(ConnectionError, match="Redis unavailable"):
        dispatcher.dispatch_due_jobs()

    assert session.rolled_back is True
    assert session.committed is False
    assert session.closed is True


@pytest.mark.parametrize("batch_size", [0, -1, 501])
def test_dispatcher_rejects_invalid_batch_size(batch_size):
    with pytest.raises(ValueError):
        dispatcher.dispatch_due_jobs(batch_size=batch_size)


def test_dispatcher_rejects_invalid_poll_interval():
    with pytest.raises(ValueError):
        dispatcher.run_dispatcher(poll_interval_seconds=0)


class FakeRecoverySession:
    def __init__(self, job, attempt, version, post):
        self.job = job
        self.attempt = attempt
        self.version = version
        self.post = post
        self.scalar_calls = 0
        self.scalars_calls = 0
        self.committed = False
        self.rolled_back = False
        self.closed = False

    def scalars(self, statement):
        self.scalars_calls += 1
        if self.scalars_calls == 1:
            return FakeResult([self.job])
        return FakeResult([self.job])

    def scalar(self, statement):
        self.scalar_calls += 1
        values = {
            1: self.attempt,
            2: self.version,
            3: self.post,
        }
        return values[self.scalar_calls]

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


@pytest.mark.parametrize(
    ("attempt_number", "expected_status", "expected_delay"),
    [
        (1, JobStatus.PENDING, 5),
        (2, JobStatus.PENDING, 15),
        (3, JobStatus.FAILED, None),
    ],
)
def test_recovery_reschedules_stuck_jobs_using_retry_policy(
    monkeypatch,
    attempt_number,
    expected_status,
    expected_delay,
):
    from datetime import timedelta

    from app.models.entities import JobStatus, PostStatus

    now = datetime.now(timezone.utc)
    job = make_job()
    job.post_version_id = uuid4()
    job.status = JobStatus.PROCESSING
    job.attempts = attempt_number
    job.retry_cycle_attempts = attempt_number
    job.next_run_at = None
    job.last_error = None

    attempt = SimpleNamespace(
        job_id=job.id,
        attempt_number=attempt_number,
        status=JobStatus.PROCESSING,
        started_at=now - timedelta(seconds=600),
        finished_at=None,
        error_message=None,
        response_metadata={},
    )
    version = SimpleNamespace(id=job.post_version_id, post_id=uuid4())
    post = SimpleNamespace(status=PostStatus.PUBLISHING)

    session = FakeRecoverySession(job, attempt, version, post)
    monkeypatch.setattr(dispatcher, "SessionLocal", lambda: session)

    recovered = dispatcher.recover_stuck_processing_jobs(now=now)

    assert recovered == 1
    assert job.status == expected_status
    assert attempt.status == JobStatus.FAILED
    assert attempt.finished_at == now
    assert attempt.error_message is not None
    assert "Worker interrupted" in attempt.error_message
    assert attempt.response_metadata["recovered"] is True
    assert job.last_error == attempt.error_message
    assert job.dispatched_at is None

    if expected_delay is None:
        assert job.next_run_at is None
        assert post.status == PostStatus.FAILED
    else:
        assert job.next_run_at == now + timedelta(seconds=expected_delay)
        assert post.status == PostStatus.PUBLISHING

    assert session.committed is True
    assert session.closed is True


def test_recovery_does_not_change_job_when_no_stale_jobs_exist(monkeypatch):
    session = FakeSession([])
    monkeypatch.setattr(dispatcher, "SessionLocal", lambda: session)

    assert dispatcher.recover_stuck_processing_jobs() == 0
    assert session.rolled_back is True
    assert session.closed is True


@pytest.mark.parametrize(
    ("batch_size", "stale_after_seconds"),
    [
        (0, 300),
        (501, 300),
        (20, 0),
        (20, -1),
    ],
)
def test_recovery_rejects_invalid_limits(batch_size, stale_after_seconds):
    with pytest.raises(ValueError):
        dispatcher.recover_stuck_processing_jobs(
            batch_size=batch_size,
            stale_after_seconds=stale_after_seconds,
        )


def test_stale_recovery_threshold_exceeds_worker_timeout():
    assert dispatcher.WORKER_TIMEOUT_SECONDS == 300
    assert dispatcher.STALE_PROCESSING_SECONDS > dispatcher.WORKER_TIMEOUT_SECONDS
    assert dispatcher.STALE_PROCESSING_SECONDS == 360
