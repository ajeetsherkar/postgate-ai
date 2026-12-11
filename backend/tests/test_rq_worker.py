from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.workers import publishing as worker


class FakeSession:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True


def test_worker_executes_publish_job_and_closes_session(monkeypatch):
    job_id = uuid4()
    session = FakeSession()
    calls = []

    job = SimpleNamespace(
        id=job_id,
        status=SimpleNamespace(value="succeeded"),
        attempts=1,
        platform=SimpleNamespace(value="facebook"),
    )

    monkeypatch.setattr(worker, "SessionLocal", lambda: session)

    def fake_process(db, received_id):
        calls.append((db, received_id))
        return job

    monkeypatch.setattr(worker, "process_publish_job", fake_process)

    result = worker.execute_publish_job(str(job_id))

    assert calls == [(session, job_id)]
    assert result == {
        "job_id": str(job_id),
        "status": "succeeded",
        "attempts": 1,
        "platform": "facebook",
    }
    assert session.closed is True


def test_worker_closes_session_when_execution_fails(monkeypatch):
    session = FakeSession()
    job_id = uuid4()

    monkeypatch.setattr(worker, "SessionLocal", lambda: session)

    def fake_process(db, received_id):
        assert db is session
        assert received_id == job_id
        raise RuntimeError("Simulated worker failure")

    monkeypatch.setattr(worker, "process_publish_job", fake_process)

    with pytest.raises(RuntimeError, match="Simulated worker failure"):
        worker.execute_publish_job(str(job_id))

    assert session.closed is True


def test_worker_rejects_invalid_job_uuid(monkeypatch):
    session = FakeSession()
    monkeypatch.setattr(worker, "SessionLocal", lambda: session)

    with pytest.raises(ValueError):
        worker.execute_publish_job("not-a-uuid")

    assert session.closed is True
