import os
from uuid import uuid4

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models.entities import (
    Approval,
    ApprovalStatus,
    JobStatus,
    Post,
    PublishJob,
    PostStatus,
    PostVersion,
    User,
)
from app.schemas.approval import ApprovalRequest


class VersionNotFoundError(Exception):
    pass


class FlaggedVersionCannotBeApprovedError(Exception):
    pass


def _get_demo_reviewer(db: Session) -> User:
    email = os.getenv("DEMO_REVIEWER_EMAIL", "demo@postgate.local").strip().lower()
    if not email:
        raise ValueError("DEMO_REVIEWER_EMAIL cannot be empty")

    reviewer_id = uuid4()

    statement = (
        insert(User)
        .values(
            id=reviewer_id,
            email=email,
            password_hash="!demo-reviewer-login-disabled",
            full_name="PostGate Demo Reviewer",
            is_active=True,
        )
        .on_conflict_do_nothing(index_elements=[User.email])
    )
    db.execute(statement)

    reviewer = db.scalar(select(User).where(User.email == email))
    if reviewer is None or not reviewer.is_active:
        raise RuntimeError("Configured demo reviewer is unavailable")

    return reviewer


def record_approval_decision(
    db: Session,
    request: ApprovalRequest,
) -> Approval:
    try:
        version = db.scalar(
            select(PostVersion)
            .where(PostVersion.id == request.post_version_id)
            .with_for_update()
        )
        if version is None:
            raise VersionNotFoundError("Post version was not found")

        if (
            request.status == ApprovalStatus.APPROVED
            and version.claim_check.get("status") != "passed"
        ):
            raise FlaggedVersionCannotBeApprovedError(
                "This version cannot be approved until all claim warnings are resolved"
            )

        post = db.scalar(
            select(Post)
            .where(Post.id == version.post_id)
            .with_for_update()
        )
        if post is None:
            raise VersionNotFoundError("Parent post was not found")

        reviewer = _get_demo_reviewer(db)

        approval = Approval(
            post_version_id=version.id,
            reviewer_id=reviewer.id,
            status=request.status,
            comment=request.comment,
        )
        db.add(approval)

        if request.status == ApprovalStatus.REJECTED:
            db.execute(
                update(PublishJob)
                .where(
                    PublishJob.post_version_id == version.id,
                    PublishJob.status == JobStatus.PENDING,
                )
                .values(
                    status=JobStatus.CANCELLED,
                    next_run_at=None,
                    dispatched_at=None,
                    last_error="Cancelled because the post version was rejected",
                )
            )

        latest_version_number = db.scalar(
            select(func.max(PostVersion.version_number))
            .where(PostVersion.post_id == post.id)
        )

        if version.version_number == latest_version_number:
            post.status = (
                PostStatus.APPROVED
                if request.status == ApprovalStatus.APPROVED
                else PostStatus.REJECTED
            )

        db.commit()
        db.refresh(approval)
        return approval

    except Exception:
        db.rollback()
        raise
