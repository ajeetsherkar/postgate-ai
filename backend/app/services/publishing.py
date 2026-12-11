from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import Approval, ApprovalStatus, PostVersion


class PublishVersionNotFoundError(Exception):
    pass


class VersionNotApprovedError(Exception):
    pass


def ensure_version_is_approved(db: Session, post_version_id: UUID) -> PostVersion:
    version = db.scalar(
        select(PostVersion).where(PostVersion.id == post_version_id)
    )

    if version is None:
        raise PublishVersionNotFoundError("Post version was not found")

    latest_decision = db.scalar(
        select(Approval.status)
        .where(Approval.post_version_id == post_version_id)
        .order_by(Approval.created_at.desc(), Approval.id.desc())
        .limit(1)
    )

    if latest_decision != ApprovalStatus.APPROVED:
        raise VersionNotApprovedError(
            "This exact post version must be approved before publishing"
        )

    return version
