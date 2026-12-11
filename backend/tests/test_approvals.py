from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.models.entities import Approval, ApprovalStatus, PostStatus
from app.schemas.approval import ApprovalRequest
from app.services import approvals


class FakeSession:
    def __init__(self, version=None, post=None, latest_version_number=1):
        self.results = [version, post, latest_version_number]
        self.added = []
        self.executed = []
        self.committed = False
        self.rolled_back = False

    def scalar(self, statement):
        assert self.results, "Unexpected database query"
        return self.results.pop(0)

    def add(self, value):
        self.added.append(value)

    def execute(self, statement):
        self.executed.append(statement)

    def commit(self):
        self.committed = True

    def refresh(self, value):
        if value.id is None:
            value.id = uuid4()
        if value.created_at is None:
            value.created_at = datetime.now(timezone.utc)

    def rollback(self):
        self.rolled_back = True


def make_version(status="passed", number=1):
    return SimpleNamespace(
        id=uuid4(),
        post_id=uuid4(),
        version_number=number,
        claim_check={"status": status, "warnings": []},
    )


def make_post():
    return SimpleNamespace(id=uuid4(), status=PostStatus.DRAFT)


def make_reviewer():
    return SimpleNamespace(id=uuid4(), is_active=True)


def make_request(version, decision):
    return ApprovalRequest(
        post_version_id=version.id,
        status=decision,
        comment="Reviewed by demo reviewer",
    )


def setup_reviewer(monkeypatch):
    reviewer = make_reviewer()
    monkeypatch.setattr(
        approvals,
        "_get_demo_reviewer",
        lambda db: reviewer,
    )
    return reviewer


def test_approved_decision_records_exact_version_and_reviewer(monkeypatch):
    version = make_version()
    post = make_post()
    reviewer = setup_reviewer(monkeypatch)
    session = FakeSession(version, post, latest_version_number=1)

    result = approvals.record_approval_decision(
        session,
        make_request(version, ApprovalStatus.APPROVED),
    )

    assert isinstance(result, Approval)
    assert result.post_version_id == version.id
    assert result.reviewer_id == reviewer.id
    assert result.status == ApprovalStatus.APPROVED
    assert result.comment == "Reviewed by demo reviewer"
    assert post.status == PostStatus.APPROVED
    assert session.added == [result]
    assert session.executed == []
    assert session.committed is True
    assert session.rolled_back is False


def test_flagged_version_cannot_be_approved(monkeypatch):
    version = make_version(status="flagged")
    post = make_post()
    session = FakeSession(version, post)

    with pytest.raises(approvals.FlaggedVersionCannotBeApprovedError):
        approvals.record_approval_decision(
            session,
            make_request(version, ApprovalStatus.APPROVED),
        )

    assert post.status == PostStatus.DRAFT
    assert session.added == []
    assert session.committed is False
    assert session.rolled_back is True


def test_flagged_version_can_be_rejected(monkeypatch):
    version = make_version(status="flagged")
    post = make_post()
    setup_reviewer(monkeypatch)
    session = FakeSession(version, post, latest_version_number=1)

    result = approvals.record_approval_decision(
        session,
        make_request(version, ApprovalStatus.REJECTED),
    )

    assert result.status == ApprovalStatus.REJECTED
    assert result.post_version_id == version.id
    assert post.status == PostStatus.REJECTED
    assert session.committed is True
    assert session.rolled_back is False
    assert len(session.executed) == 1
    cancellation_statement = session.executed[0]
    cancellation_sql = str(cancellation_statement).lower()
    cancellation_params = cancellation_statement.compile().params
    assert "publish_jobs" in cancellation_sql
    assert any(
        "cancelled" in str(value).lower()
        for value in cancellation_params.values()
    )


def test_older_version_decision_does_not_change_current_post_status(monkeypatch):
    version = make_version(status="passed", number=1)
    post = make_post()
    post.status = PostStatus.DRAFT
    setup_reviewer(monkeypatch)
    session = FakeSession(version, post, latest_version_number=2)

    result = approvals.record_approval_decision(
        session,
        make_request(version, ApprovalStatus.APPROVED),
    )

    assert result.post_version_id == version.id
    assert result.status == ApprovalStatus.APPROVED
    assert post.status == PostStatus.DRAFT
    assert session.committed is True


def test_missing_version_is_rolled_back(monkeypatch):
    session = FakeSession(version=None, post=None)

    with pytest.raises(approvals.VersionNotFoundError):
        approvals.record_approval_decision(
            session,
            ApprovalRequest(
                post_version_id=uuid4(),
                status=ApprovalStatus.APPROVED,
            ),
        )

    assert session.added == []
    assert session.committed is False
    assert session.rolled_back is True
