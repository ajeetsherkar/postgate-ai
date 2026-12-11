from datetime import datetime, timezone
from importlib import import_module
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.dependencies import get_db
from app.services.publishing import (
    PublishJobNotFoundError,
    PublishJobNotRetryableError,
)

main_module = import_module("app.main")


@pytest.fixture
def client():
    def override_get_db():
        yield object()

    main_module.app.dependency_overrides[get_db] = override_get_db

    with TestClient(main_module.app) as test_client:
        yield test_client

    main_module.app.dependency_overrides.clear()


def make_response():
    now = datetime.now(timezone.utc)
    return SimpleNamespace(
        id=uuid4(),
        post_version_id=uuid4(),
        platform="facebook",
        status="pending",
        scheduled_at=None,
        next_run_at=now,
        attempts=3,
        external_post_id=None,
        last_error=None,
        created_at=now,
    )


def test_manual_retry_returns_202_and_reused_job(client, monkeypatch):
    job = make_response()
    calls = []

    def fake_retry(db, job_id):
        calls.append(job_id)
        return job

    monkeypatch.setattr(main_module, "retry_publish_job", fake_retry)

    response = client.post(f"/api/publish/{job.id}/retry")

    assert response.status_code == 202
    assert response.json()["id"] == str(job.id)
    assert response.json()["status"] == "pending"
    assert calls == [job.id]


def test_manual_retry_returns_404_for_missing_job(client, monkeypatch):
    job_id = uuid4()

    def fake_retry(db, requested_id):
        raise PublishJobNotFoundError("Publishing job not found")

    monkeypatch.setattr(main_module, "retry_publish_job", fake_retry)

    response = client.post(f"/api/publish/{job_id}/retry")

    assert response.status_code == 404
    assert response.json()["detail"] == "Publishing job not found"


def test_manual_retry_returns_409_for_non_retryable_job(client, monkeypatch):
    job_id = uuid4()

    def fake_retry(db, requested_id):
        raise PublishJobNotRetryableError("Only failed jobs can be retried")

    monkeypatch.setattr(main_module, "retry_publish_job", fake_retry)

    response = client.post(f"/api/publish/{job_id}/retry")

    assert response.status_code == 409
    assert response.json()["detail"] == "Only failed jobs can be retried"


def test_immediate_publish_returns_202_without_synchronous_execution(
    client, monkeypatch
):
    job = make_response()
    version_id = uuid4()
    captured = {}

    def fake_create_jobs(db, request):
        captured["version_id"] = request.post_version_id
        captured["platforms"] = request.platforms
        return [job]

    monkeypatch.setattr(
        main_module,
        "create_immediate_publish_jobs",
        fake_create_jobs,
    )

    response = client.post(
        "/api/publish",
        json={
            "post_version_id": str(version_id),
            "platforms": ["facebook"],
        },
    )

    assert response.status_code == 202
    assert len(response.json()) == 1
    assert response.json()[0]["id"] == str(job.id)
    assert response.json()[0]["status"] == "pending"
    assert captured["version_id"] == version_id
    assert [platform.value for platform in captured["platforms"]] == [
        "facebook"
    ]
