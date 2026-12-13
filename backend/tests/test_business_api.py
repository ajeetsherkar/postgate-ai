from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.dependencies import get_db
from app.services import generation

from importlib import import_module

main_module = import_module("app.main")


@pytest.fixture
def fake_db():
    class FakeDB:
        def __init__(self):
            self.statement = None
            self.businesses = []

        def scalars(self, statement):
            self.statement = statement
            return SimpleNamespace(all=lambda: self.businesses)

    return FakeDB()


@pytest.fixture
def client(fake_db):
    def override_get_db():
        yield fake_db

    main_module.app.dependency_overrides[get_db] = override_get_db
    with TestClient(main_module.app) as test_client:
        yield test_client
    main_module.app.dependency_overrides.clear()


def test_business_list_returns_only_demo_reviewers_businesses(
    client, fake_db, monkeypatch
):
    reviewer_id = uuid4()
    business_id = uuid4()
    business = SimpleNamespace(
        id=business_id,
        owner_id=reviewer_id,
        name="Demo Coffee",
        industry="Food and Beverage",
        description="Coffee shop",
        target_audience="Coffee lovers",
        brand_tone="friendly",
        created_at=datetime.now(timezone.utc),
    )
    fake_db.businesses = [business]

    monkeypatch.setattr(
        main_module,
        "login_as_demo_reviewer",
        lambda db: SimpleNamespace(id=reviewer_id),
    )

    response = client.get("/api/businesses")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["id"] == str(business_id)
    assert response.json()[0]["owner_id"] == str(reviewer_id)

    compiled = fake_db.statement.compile()
    assert reviewer_id in compiled.params.values()


def test_generation_route_passes_demo_reviewer_owner_id(
    client, monkeypatch
):
    reviewer_id = uuid4()
    business_id = uuid4()
    captured = {}
    main_module.app.dependency_overrides[
        main_module.enforce_generate_rate_limit
    ] = lambda: None

    monkeypatch.setattr(
        main_module,
        "login_as_demo_reviewer",
        lambda db: SimpleNamespace(id=reviewer_id),
    )

    def fake_generate(db, request, owner_id):
        captured["owner_id"] = owner_id
        captured["business_id"] = request.business_id
        raise generation.BusinessNotFoundError("Business was not found")

    monkeypatch.setattr(main_module, "generate_and_save_draft", fake_generate)

    response = client.post(
        "/api/generate",
        json={
            "business_id": str(business_id),
            "topic": "A new seasonal coffee menu",
            "objective": "engagement",
            "platforms": ["instagram"],
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Business was not found"
    assert captured["owner_id"] == reviewer_id
    assert captured["business_id"] == business_id


def test_business_context_rejects_business_not_owned_by_reviewer():
    business_id = uuid4()
    owner_id = uuid4()
    captured = {}

    class FakeSession:
        def scalar(self, statement):
            captured["statement"] = statement
            return None

    with pytest.raises(generation.BusinessNotFoundError):
        generation._get_business_context(
            FakeSession(),
            business_id,
            owner_id,
        )

    compiled = captured["statement"].compile()
    assert business_id in compiled.params.values()
    assert owner_id in compiled.params.values()
