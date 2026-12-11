from uuid import uuid4

from app.models.entities import Post, PostStatus, PostVersion
from app.schemas.post import PostEditRequest
from app.services import versions


class FakeSession:
    def __init__(self, post, verified_facts=None, current_max=0, business=None):
        self.post = post
        self.verified_facts = verified_facts or []
        self.current_max = current_max
        self.business = business
        self.scalar_calls = 0
        self.added = []
        self.executed = []
        self.committed = False
        self.rolled_back = False
        self.flushed = False

    def scalar(self, statement):
        self.scalar_calls += 1
        if self.scalar_calls == 1:
            return self.post
        if self.business is not None and self.scalar_calls == 2:
            return self.business
        return self.current_max

    def execute(self, statement):
        self.executed.append(statement)

    def scalars(self, statement):
        class Result:
            def __init__(self, values):
                self.values = values

            def all(self):
                return self.values

        return Result(self.verified_facts)

    def add(self, value):
        self.added.append(value)

    def flush(self):
        self.flushed = True

    def commit(self):
        self.committed = True

    def refresh(self, value):
        if value.id is None:
            value.id = uuid4()
        if value.created_at is None:
            from datetime import datetime, timezone
            value.created_at = datetime.now(timezone.utc)

    def rollback(self):
        self.rolled_back = True


def make_post():
    return Post(
        id=uuid4(),
        business_id=uuid4(),
        status=PostStatus.APPROVED,
    )


def make_edit_request(caption="Freshly brewed coffee is waiting for you."):
    return PostEditRequest(
        caption=caption,
        hashtags=["Coffee"],
        call_to_action="Visit us today!",
        platforms=["instagram"],
    )


def test_edit_creates_next_version_and_preserves_claim_check(monkeypatch):
    post = make_post()
    session = FakeSession(
        post=post,
        verified_facts=["Serves freshly brewed coffee."],
        current_max=2,
    )
    captured = {}

    def fake_validation(**kwargs):
        captured.update(kwargs)
        return {
            "caption": kwargs["caption"],
            "hashtags": kwargs["hashtags"],
            "call_to_action": kwargs["call_to_action"],
            "warnings": [],
            "validation_passed": True,
            "rewrite_attempted": False,
        }

    monkeypatch.setattr(versions, "validate_and_rewrite", fake_validation)

    result = versions.create_edited_version(
        session,
        post.id,
        make_edit_request(),
    )

    assert isinstance(result, PostVersion)
    assert result.version_number == 3
    assert result.post_id == post.id
    assert result.caption == "Freshly brewed coffee is waiting for you."
    assert result.claim_check["status"] == "passed"
    assert result.claim_check["warnings"] == []
    assert captured["verified_facts"] == ["Serves freshly brewed coffee."]
    assert result.generation_metadata["source"] == "user_edit"
    assert post.status == PostStatus.DRAFT
    assert session.committed is True
    assert session.rolled_back is False
    assert session.flushed is True


def test_edit_rechecks_claims_and_keeps_flagged_result(monkeypatch):
    post = make_post()
    session = FakeSession(post=post, current_max=1)

    def fake_validation(**kwargs):
        return {
            "caption": kwargs["caption"],
            "hashtags": kwargs["hashtags"],
            "call_to_action": kwargs["call_to_action"],
            "warnings": [{
                "claim": "Guaranteed 90 percent improvement",
                "reason": "No verified fact supports this claim.",
                "severity": "high",
                "supported_by_verified_fact": False,
            }],
            "validation_passed": False,
            "rewrite_attempted": True,
        }

    monkeypatch.setattr(versions, "validate_and_rewrite", fake_validation)

    result = versions.create_edited_version(
        session,
        post.id,
        make_edit_request("Guaranteed 90 percent improvement."),
    )

    assert result.version_number == 2
    assert result.claim_check["status"] == "flagged"
    assert len(result.claim_check["warnings"]) == 1
    assert result.claim_check["rewrite_attempted"] is True
    assert post.status == PostStatus.DRAFT


def test_edit_creates_new_version_without_mutating_previous_versions(monkeypatch):
    post = make_post()
    previous_version = PostVersion(
        id=uuid4(),
        post_id=post.id,
        version_number=1,
        caption="Original caption",
        hashtags=["Original"],
        call_to_action=None,
        platforms=["instagram"],
        claim_check={"status": "passed", "warnings": []},
        generation_metadata={"source": "original_generation"},
    )
    session = FakeSession(post=post, current_max=1)

    monkeypatch.setattr(
        versions,
        "validate_and_rewrite",
        lambda **kwargs: {
            "caption": kwargs["caption"],
            "hashtags": kwargs["hashtags"],
            "call_to_action": kwargs["call_to_action"],
            "warnings": [],
            "validation_passed": True,
            "rewrite_attempted": False,
        },
    )

    original_caption = previous_version.caption
    result = versions.create_edited_version(
        session,
        post.id,
        make_edit_request("Updated caption"),
    )

    assert result.version_number == 2
    assert previous_version.caption == original_caption
    assert previous_version.version_number == 1
    assert result.id != previous_version.id


def test_missing_post_is_rolled_back():
    session = FakeSession(post=None)

    try:
        versions.create_edited_version(
            session,
            uuid4(),
            make_edit_request(),
        )
        assert False, "Expected PostNotFoundError"
    except versions.PostNotFoundError:
        pass

    assert session.rolled_back is True
    assert session.committed is False
    assert session.added == []


def make_generate_request(business_id):
    from app.schemas.generation import GenerateRequest

    return GenerateRequest(
        business_id=business_id,
        topic="Coffee shop weekend promotion",
        objective="engagement",
        platforms=["instagram"],
        additional_context="Friendly and welcoming tone",
    )


def test_regeneration_creates_next_version_and_records_gemini_metadata(monkeypatch):
    from types import SimpleNamespace

    post = make_post()
    business = SimpleNamespace(
        id=post.business_id,
        name="Test Coffee",
        industry="Cafe",
    )
    session = FakeSession(
        post=post,
        verified_facts=["Serves freshly brewed coffee."],
        current_max=2,
        business=business,
    )
    captured = {}

    def fake_generate(request, supplied_business, facts):
        captured["request"] = request
        captured["business"] = supplied_business
        captured["facts"] = facts
        return versions.GeminiDraft(
            caption="Enjoy our freshly brewed coffee.",
            hashtags=["Coffee"],
            call_to_action="Visit us today!",
        )

    def fake_validation(**kwargs):
        captured["validation"] = kwargs
        return {
            "caption": kwargs["caption"],
            "hashtags": kwargs["hashtags"],
            "call_to_action": kwargs["call_to_action"],
            "warnings": [],
            "validation_passed": True,
            "rewrite_attempted": False,
        }

    monkeypatch.setattr(versions, "_generate_with_gemini", fake_generate)
    monkeypatch.setattr(versions, "validate_and_rewrite", fake_validation)

    result = versions.regenerate_post_version(
        session,
        post.id,
        make_generate_request(post.business_id),
    )

    assert isinstance(result, PostVersion)
    assert result.version_number == 3
    assert result.post_id == post.id
    assert result.caption == "Enjoy our freshly brewed coffee."
    assert result.claim_check["status"] == "passed"
    assert result.generation_metadata["source"] == "gemini_regeneration"
    assert result.generation_metadata["provider"] == "google"
    assert result.generation_metadata["topic"] == "Coffee shop weekend promotion"
    assert captured["business"] is business
    assert captured["facts"] == ["Serves freshly brewed coffee."]
    assert session.committed is True
    assert session.rolled_back is False
    assert post.status == PostStatus.DRAFT


def test_regeneration_rechecks_and_preserves_flagged_claims(monkeypatch):
    from types import SimpleNamespace

    post = make_post()
    business = SimpleNamespace(
        id=post.business_id,
        name="Test Coffee",
        industry="Cafe",
    )
    session = FakeSession(
        post=post,
        current_max=1,
        business=business,
    )

    monkeypatch.setattr(
        versions,
        "_generate_with_gemini",
        lambda request, supplied_business, facts: versions.GeminiDraft(
            caption="Our coffee guarantees 90 percent better productivity.",
            hashtags=["Coffee"],
            call_to_action=None,
        ),
    )

    def fake_validation(**kwargs):
        return {
            "caption": kwargs["caption"],
            "hashtags": kwargs["hashtags"],
            "call_to_action": kwargs["call_to_action"],
            "warnings": [{
                "claim": "90 percent better productivity",
                "reason": "No verified fact supports this statistic.",
                "severity": "high",
                "supported_by_verified_fact": False,
            }],
            "validation_passed": False,
            "rewrite_attempted": True,
        }

    monkeypatch.setattr(versions, "validate_and_rewrite", fake_validation)

    result = versions.regenerate_post_version(
        session,
        post.id,
        make_generate_request(post.business_id),
    )

    assert result.version_number == 2
    assert result.claim_check["status"] == "flagged"
    assert result.claim_check["rewrite_attempted"] is True
    assert len(result.claim_check["warnings"]) == 1
    assert session.committed is True
    assert post.status == PostStatus.DRAFT


def test_regeneration_rejects_business_mismatch_without_calling_gemini(monkeypatch):
    post = make_post()
    session = FakeSession(post=post)
    calls = {"gemini": 0}

    def fake_generate(*args, **kwargs):
        calls["gemini"] += 1
        raise AssertionError("Gemini must not run for a mismatched business")

    monkeypatch.setattr(versions, "_generate_with_gemini", fake_generate)

    try:
        versions.regenerate_post_version(
            session,
            post.id,
            make_generate_request(uuid4()),
        )
        assert False, "Expected VersionBusinessMismatchError"
    except versions.VersionBusinessMismatchError:
        pass

    assert calls["gemini"] == 0
    assert session.committed is False
    assert session.rolled_back is True
    assert session.added == []
