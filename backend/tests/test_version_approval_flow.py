from uuid import uuid4

from app.models.entities import Approval, ApprovalStatus, Post, PostStatus
from app.schemas.approval import ApprovalRequest
from app.schemas.post import PostEditRequest
from app.services import approvals, versions


class ApprovalSession:
    def __init__(self, version, post, latest_version):
        self.results = [version, post, latest_version]
        self.added = []
        self.committed = False
        self.rolled_back = False

    def scalar(self, statement):
        return self.results.pop(0)

    def add(self, value):
        self.added.append(value)

    def commit(self):
        self.committed = True

    def refresh(self, value):
        if value.id is None:
            value.id = uuid4()

    def rollback(self):
        self.rolled_back = True


class EditSession:
    def __init__(self, post, current_max):
        self.results = [post, current_max]
        self.added = []
        self.executed = []
        self.committed = False
        self.rolled_back = False

    def scalar(self, statement):
        return self.results.pop(0)

    def execute(self, statement):
        self.executed.append(statement)

    def scalars(self, statement):
        class Result:
            def all(self):
                return []

        return Result()

    def add(self, value):
        self.added.append(value)

    def flush(self):
        pass

    def commit(self):
        self.committed = True

    def refresh(self, value):
        if value.id is None:
            value.id = uuid4()

    def rollback(self):
        self.rolled_back = True


def test_edit_after_approval_creates_unapproved_new_version(monkeypatch):
    post = Post(
        id=uuid4(),
        business_id=uuid4(),
        status=PostStatus.DRAFT,
    )

    original_version = type("Version", (), {})()
    original_version.id = uuid4()
    original_version.post_id = post.id
    original_version.version_number = 1
    original_version.claim_check = {"status": "passed", "warnings": []}

    reviewer = type("Reviewer", (), {})()
    reviewer.id = uuid4()
    reviewer.is_active = True

    monkeypatch.setattr(
        approvals,
        "_get_demo_reviewer",
        lambda db: reviewer,
    )

    approval_session = ApprovalSession(
        original_version,
        post,
        latest_version=1,
    )

    original_approval = approvals.record_approval_decision(
        approval_session,
        ApprovalRequest(
            post_version_id=original_version.id,
            status=ApprovalStatus.APPROVED,
            comment="Approved original version",
        ),
    )

    assert isinstance(original_approval, Approval)
    assert original_approval.post_version_id == original_version.id
    assert post.status == PostStatus.APPROVED
    assert approval_session.committed is True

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

    edit_session = EditSession(post, current_max=1)

    new_version = versions.create_edited_version(
        edit_session,
        post.id,
        PostEditRequest(
            caption="Updated caption after approval",
            hashtags=["Updated"],
            call_to_action="Visit us today!",
            platforms=["instagram"],
        ),
    )

    assert new_version.version_number == 2
    assert new_version.id != original_version.id
    assert new_version.post_id == post.id
    assert original_approval.post_version_id == original_version.id
    assert post.status == PostStatus.DRAFT
    assert len(edit_session.executed) == 1
    cancellation_statement = edit_session.executed[0]
    cancellation_sql = str(cancellation_statement).lower()
    cancellation_params = cancellation_statement.compile().params
    assert "publish_jobs" in cancellation_sql
    assert any(
        "cancelled" in str(value).lower()
        for value in cancellation_params.values()
    )
    assert edit_session.committed is True
    assert edit_session.rolled_back is False
