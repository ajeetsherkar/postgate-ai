from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.dependencies import get_db
from app.models.entities import ApprovalStatus
from importlib import import_module

main_module = import_module("app.main")


@pytest.fixture
def fake_db():
    class FakeDB:
        def __init__(self):
            self.scalar_result = None
            self.list_result = []
            self.statements = []

        def scalar(self, statement):
            self.statements.append(statement)
            return self.scalar_result

        def scalars(self, statement):
            self.statements.append(statement)
            return SimpleNamespace(all=lambda: self.list_result)

    return FakeDB()


@pytest.fixture
def client(fake_db):
    def override_get_db():
        yield fake_db

    main_module.app.dependency_overrides[get_db] = override_get_db
    with TestClient(main_module.app) as test_client:
        yield test_client
    main_module.app.dependency_overrides.clear()


def set_demo_reviewer(monkeypatch, reviewer_id):
    monkeypatch.setattr(
        main_module,
        "login_as_demo_reviewer",
        lambda db: SimpleNamespace(id=reviewer_id),
    )


def test_list_posts_filters_by_demo_business_owner(
    client, fake_db, monkeypatch
):
    reviewer_id = uuid4()
    set_demo_reviewer(monkeypatch, reviewer_id)

    response = client.get("/api/posts")

    assert response.status_code == 200
    assert response.json() == []
    compiled = fake_db.statements[0].compile()
    assert reviewer_id in compiled.params.values()


def test_list_post_versions_checks_post_ownership(
    client, fake_db, monkeypatch
):
    reviewer_id = uuid4()
    post_id = uuid4()
    version_id = uuid4()
    set_demo_reviewer(monkeypatch, reviewer_id)

    fake_db.scalar_result = SimpleNamespace(id=post_id)
    fake_db.list_result = [
        SimpleNamespace(
            id=version_id,
            post_id=post_id,
            version_number=1,
            caption="A fresh coffee post.",
            hashtags=["Coffee"],
            call_to_action="Visit us today.",
            platforms=["instagram"],
            claim_check={
                "status": "passed",
                "warnings": [],
                "rewrite_attempted": False,
                "checker": "test",
                "checked_at": datetime.now(timezone.utc).isoformat(),
            },
            created_at=datetime.now(timezone.utc),
        )
    ]

    response = client.get(f"/api/posts/{post_id}/versions")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["id"] == str(version_id)
    compiled = fake_db.statements[0].compile()
    assert reviewer_id in compiled.params.values()


def test_list_post_approvals_checks_post_ownership(
    client, fake_db, monkeypatch
):
    reviewer_id = uuid4()
    post_id = uuid4()
    approval_id = uuid4()
    version_id = uuid4()
    reviewer_record_id = uuid4()
    set_demo_reviewer(monkeypatch, reviewer_id)

    fake_db.scalar_result = SimpleNamespace(id=post_id)
    fake_db.list_result = [
        SimpleNamespace(
            id=approval_id,
            post_version_id=version_id,
            reviewer_id=reviewer_record_id,
            status=ApprovalStatus.APPROVED,
            comment="Approved for publishing.",
            created_at=datetime.now(timezone.utc),
        )
    ]

    response = client.get(f"/api/posts/{post_id}/approvals")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["id"] == str(approval_id)
    assert response.json()[0]["status"] == "approved"
    compiled = fake_db.statements[0].compile()
    assert reviewer_id in compiled.params.values()


def test_post_versions_returns_404_for_unowned_post(
    client, fake_db, monkeypatch
):
    set_demo_reviewer(monkeypatch, uuid4())
    fake_db.scalar_result = None

    response = client.get(f"/api/posts/{uuid4()}/versions")

    assert response.status_code == 404
    assert response.json()["detail"] == "Post was not found"
    assert len(fake_db.statements) == 1


def test_post_approvals_returns_404_for_unowned_post(
    client, fake_db, monkeypatch
):
    set_demo_reviewer(monkeypatch, uuid4())
    fake_db.scalar_result = None

    response = client.get(f"/api/posts/{uuid4()}/approvals")

    assert response.status_code == 404
    assert response.json()["detail"] == "Post was not found"
    assert len(fake_db.statements) == 1
