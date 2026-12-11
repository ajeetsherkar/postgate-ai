import os
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models.entities import (
    Business,
    BusinessFact,
    Platform,
    Post,
    PostStatus,
    PostVersion,
    JobStatus,
    PublishJob,
)
from app.schemas.generation import GenerateRequest
from app.schemas.post import PostEditRequest
from app.services.claims import validate_and_rewrite
from app.services.generation import (
    GeminiDraft,
    _generate_with_gemini,
)


class PostNotFoundError(Exception):
    pass


class VersionBusinessMismatchError(Exception):
    pass


def _get_locked_post(db: Session, post_id: UUID) -> Post:
    post = db.scalar(
        select(Post)
        .where(Post.id == post_id)
        .with_for_update()
    )
    if post is None:
        raise PostNotFoundError("Post was not found")
    return post


def _get_verified_facts(db: Session, business_id: UUID) -> list[str]:
    return list(
        db.scalars(
            select(BusinessFact.fact)
            .where(
                BusinessFact.business_id == business_id,
                BusinessFact.is_verified.is_(True),
            )
            .order_by(BusinessFact.created_at.asc())
        ).all()
    )


def _save_new_version(
    db: Session,
    post: Post,
    caption: str,
    hashtags: list[str],
    call_to_action: str | None,
    platforms: list[str],
    verified_facts: list[str],
    generation_metadata: dict,
) -> PostVersion:
    checked = validate_and_rewrite(
        caption=caption.strip(),
        hashtags=hashtags,
        call_to_action=call_to_action,
        verified_facts=verified_facts,
    )

    claim_check = {
        "status": "passed" if checked["validation_passed"] else "flagged",
        "warnings": checked["warnings"],
        "rewrite_attempted": checked["rewrite_attempted"],
        "checker": "langgraph_deterministic_and_llm_v1",
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }

    current_max = db.scalar(
        select(func.max(PostVersion.version_number))
        .where(PostVersion.post_id == post.id)
    )
    next_version_number = (current_max or 0) + 1

    version = PostVersion(
        post_id=post.id,
        version_number=next_version_number,
        caption=checked["caption"],
        hashtags=checked["hashtags"],
        call_to_action=checked["call_to_action"],
        platforms=platforms,
        claim_check=claim_check,
        generation_metadata={
            **generation_metadata,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "claim_checker": claim_check["checker"],
        },
    )

    db.add(version)

    # A new version invalidates pending publishing jobs for older versions.
    previous_version_ids = select(PostVersion.id).where(
        PostVersion.post_id == post.id,
        PostVersion.version_number <= current_max,
    )
    db.execute(
        update(PublishJob)
        .where(
            PublishJob.post_version_id.in_(previous_version_ids),
            PublishJob.status == JobStatus.PENDING,
        )
        .values(
            status=JobStatus.CANCELLED,
            next_run_at=None,
            dispatched_at=None,
            last_error="Cancelled because a newer post version was created",
        )
    )

    # A changed version must not inherit the previous post-level approval state.
    post.status = PostStatus.DRAFT

    db.flush()
    db.commit()
    db.refresh(version)

    return version


def create_edited_version(
    db: Session,
    post_id: UUID,
    request: PostEditRequest,
) -> PostVersion:
    try:
        post = _get_locked_post(db, post_id)
        verified_facts = _get_verified_facts(db, post.business_id)

        return _save_new_version(
            db=db,
            post=post,
            caption=request.caption,
            hashtags=request.hashtags,
            call_to_action=request.call_to_action,
            platforms=[platform.value for platform in request.platforms],
            verified_facts=verified_facts,
            generation_metadata={
                "source": "user_edit",
            },
        )
    except Exception:
        db.rollback()
        raise


def regenerate_post_version(
    db: Session,
    post_id: UUID,
    request: GenerateRequest,
) -> PostVersion:
    try:
        post = _get_locked_post(db, post_id)

        if post.business_id != request.business_id:
            raise VersionBusinessMismatchError(
                "The requested business does not own this post"
            )

        business = db.scalar(
            select(Business).where(Business.id == post.business_id)
        )
        if business is None:
            raise PostNotFoundError("Post business was not found")

        verified_facts = _get_verified_facts(db, post.business_id)
        draft: GeminiDraft = _generate_with_gemini(
            request,
            business,
            verified_facts,
        )

        return _save_new_version(
            db=db,
            post=post,
            caption=draft.caption,
            hashtags=draft.hashtags,
            call_to_action=draft.call_to_action,
            platforms=[platform.value for platform in request.platforms],
            verified_facts=verified_facts,
            generation_metadata={
                "source": "gemini_regeneration",
                "provider": "google",
                "model": os.getenv("GEMINI_MODEL"),
                "topic": request.topic,
                "objective": request.objective,
                "generated_at": datetime.now(timezone.utc).isoformat(),
            },
        )
    except Exception:
        db.rollback()
        raise
