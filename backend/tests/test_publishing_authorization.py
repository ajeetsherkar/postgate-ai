from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.models.entities import ApprovalStatus
from app.services.publishing import (
    PublishVersionNotFoundError,
    VersionNotApprovedError,
    ensure_version_is_approved,
)


class FakeSession:
    def __init__(self, version, decision):
        self.results = [version, decision]

    def scalar(self, statement):
        return self.results.pop(0)


def make_version():
    return SimpleNamespace(
        id=uuid4(),
        post_id=uuid4(),
        version_number=1,
    )


def test_approved_exact_version_is_authorized():
    version = make_version()
    db = FakeSession(version, ApprovalStatus.APPROVED)

    result = ensure_version_is_approved(db, version.id)

    assert result is version


def test_version_without_approval_is_blocked():
    version = make_version()
    db = FakeSession(version, None)

    with pytest.raises(VersionNotApprovedError):
        ensure_version_is_approved(db, version.id)


def test_rejected_version_is_blocked():
    version = make_version()
    db = FakeSession(version, ApprovalStatus.REJECTED)

    with pytest.raises(VersionNotApprovedError):
        ensure_version_is_approved(db, version.id)


def test_missing_version_is_rejected():
    db = FakeSession(None, None)

    with pytest.raises(PublishVersionNotFoundError):
        ensure_version_is_approved(db, uuid4())
