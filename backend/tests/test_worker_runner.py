from unittest.mock import Mock

import pytest

from app.workers import run as worker_run
from app.services.dispatcher import QUEUE_NAME


def test_worker_runner_requires_redis_url(monkeypatch):
    monkeypatch.delenv("REDIS_URL", raising=False)

    with pytest.raises(RuntimeError, match="REDIS_URL"):
        worker_run.run_worker()


def test_worker_runner_connects_and_starts_worker(monkeypatch):
    monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/0")
    monkeypatch.setenv("RQ_WORKER_NAME", "test-postgate-worker")
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")

    connection = Mock()
    redis_factory = Mock(return_value=connection)
    worker_instance = Mock()
    worker_factory = Mock(return_value=worker_instance)

    monkeypatch.setattr(worker_run.Redis, "from_url", redis_factory)
    monkeypatch.setattr(worker_run, "Worker", worker_factory)

    worker_run.run_worker()

    redis_factory.assert_called_once_with("redis://localhost:6379/0")
    connection.ping.assert_called_once_with()

    worker_factory.assert_called_once_with(
        [QUEUE_NAME],
        connection=connection,
        name="test-postgate-worker",
    )
    worker_instance.work.assert_called_once_with(with_scheduler=False)


def test_worker_runner_uses_default_worker_name(monkeypatch):
    monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/0")
    monkeypatch.delenv("RQ_WORKER_NAME", raising=False)

    connection = Mock()
    worker_instance = Mock()

    monkeypatch.setattr(
        worker_run.Redis,
        "from_url",
        Mock(return_value=connection),
    )
    worker_factory = Mock(return_value=worker_instance)
    monkeypatch.setattr(worker_run, "Worker", worker_factory)

    worker_run.run_worker()

    assert worker_factory.call_args.kwargs["name"].startswith("postgate-publishing-worker-")
    worker_instance.work.assert_called_once_with(with_scheduler=False)


def test_worker_runner_propagates_redis_connection_failure(monkeypatch):
    monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/0")

    connection = Mock()
    connection.ping.side_effect = ConnectionError("Redis unavailable")

    monkeypatch.setattr(
        worker_run.Redis,
        "from_url",
        Mock(return_value=connection),
    )

    with pytest.raises(ConnectionError, match="Redis unavailable"):
        worker_run.run_worker()
