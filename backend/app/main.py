import os
from uuid import UUID
from redis import Redis
from redis.exceptions import RedisError
from fastapi import Request

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dependencies import get_db
from app.models.entities import Approval, Business, JobAttempt, Post, PostVersion, PublishJob
from app.schemas.generation import GenerateRequest, GenerateResponse
from app.schemas.auth import DemoLoginResponse
from app.schemas.business import BusinessResponse
from app.schemas.approval import ApprovalRequest, ApprovalResponse
from app.schemas.post import PostResponse, PostVersionResponse, PostEditRequest
from app.schemas.publishing import PublishRequest, ScheduleRequest, PublishJobResponse, PublishJobHistoryResponse
from app.services.generation import (
    BusinessNotFoundError,
    GeminiGenerationError,
    GeminiTimeoutError,
    InvalidGenerationOutputError,
    generate_and_save_draft,
)
from app.services.auth import login_as_demo_reviewer
from app.services.publishing import (
    create_immediate_publish_jobs,
    create_scheduled_publish_jobs,
    retry_publish_job,
    PublishJobNotFoundError,
    PublishJobNotRetryableError,
    InvalidScheduleTimeError,
    PublishQueueError,
    PublishVersionNotFoundError,
    VersionNotApprovedError,
    InvalidPublishPlatformsError,
)
from app.services.approvals import (
    FlaggedVersionCannotBeApprovedError,
    VersionNotFoundError,
    record_approval_decision,
)

from app.services.versions import (
    PostNotFoundError,
    VersionBusinessMismatchError,
    create_edited_version,
    regenerate_post_version,
)


app = FastAPI(
    title="PostGate AI API",
    description="AI-powered social media publishing platform",
    version="1.0.0",
)

frontend_origin = os.getenv("FRONTEND_ORIGIN", "").strip().rstrip("/")

allowed_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

if frontend_origin:
    allowed_origins.append(frontend_origin)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "application": "PostGate AI",
        "version": "1.0.0",
    }


@app.get("/")
def root():
    return {"message": "Welcome to PostGate AI API"}


@app.get(
    "/api/businesses",
    response_model=list[BusinessResponse],
)
def list_demo_businesses(db: Session = Depends(get_db)):
    try:
        reviewer = login_as_demo_reviewer(db)
        statement = (
            select(Business)
            .where(Business.owner_id == reviewer.id)
            .order_by(Business.name.asc())
        )
        return db.scalars(statement).all()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve demo businesses",
        ) from exc


@app.get(
    "/api/posts",
    response_model=list[PostResponse],
)
def list_demo_posts(db: Session = Depends(get_db)):
    try:
        reviewer = login_as_demo_reviewer(db)
        statement = (
            select(Post)
            .join(Business, Post.business_id == Business.id)
            .where(Business.owner_id == reviewer.id)
            .order_by(Post.updated_at.desc())
        )
        return db.scalars(statement).all()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve demo posts",
        ) from exc


@app.get(
    "/api/posts/{post_id}/versions",
    response_model=list[PostVersionResponse],
)
def list_post_versions(
    post_id: UUID,
    db: Session = Depends(get_db),
):
    try:
        reviewer = login_as_demo_reviewer(db)
        post = db.scalar(
            select(Post)
            .join(Business, Post.business_id == Business.id)
            .where(
                Post.id == post_id,
                Business.owner_id == reviewer.id,
            )
        )
        if post is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Post was not found",
            )

        statement = (
            select(PostVersion)
            .where(PostVersion.post_id == post_id)
            .order_by(PostVersion.version_number.desc())
        )
        return db.scalars(statement).all()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve post versions",
        ) from exc


@app.get(
    "/api/posts/{post_id}/approvals",
    response_model=list[ApprovalResponse],
)
def list_post_approvals(
    post_id: UUID,
    db: Session = Depends(get_db),
):
    try:
        reviewer = login_as_demo_reviewer(db)
        post = db.scalar(
            select(Post)
            .join(Business, Post.business_id == Business.id)
            .where(
                Post.id == post_id,
                Business.owner_id == reviewer.id,
            )
        )
        if post is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Post was not found",
            )

        statement = (
            select(Approval)
            .join(PostVersion, Approval.post_version_id == PostVersion.id)
            .where(PostVersion.post_id == post_id)
            .order_by(Approval.created_at.desc())
        )
        return db.scalars(statement).all()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve post approvals",
        ) from exc


@app.get(
    "/api/posts/{post_id}/publishing-jobs",
    response_model=list[PublishJobHistoryResponse],
)
def list_post_publishing_jobs(
    post_id: UUID,
    db: Session = Depends(get_db),
):
    try:
        reviewer = login_as_demo_reviewer(db)
        post = db.scalar(
            select(Post)
            .join(Business, Post.business_id == Business.id)
            .where(
                Post.id == post_id,
                Business.owner_id == reviewer.id,
            )
        )
        if post is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Post was not found",
            )

        statement = (
            select(PublishJob)
            .join(PostVersion, PublishJob.post_version_id == PostVersion.id)
            .where(PostVersion.post_id == post_id)
            .order_by(PublishJob.created_at.desc())
        )
        jobs = db.scalars(statement).all()
        return [
            {
                "id": job.id,
                "post_version_id": job.post_version_id,
                "platform": job.platform,
                "status": job.status.value if hasattr(job.status, "value") else job.status,
                "scheduled_at": job.scheduled_at,
                "next_run_at": job.next_run_at,
                "attempts": job.attempts,
                "external_post_id": job.external_post_id,
                "last_error": job.last_error,
                "created_at": job.created_at,
                "attempts_log": [
                    {
                        "id": attempt.id,
                        "attempt_number": attempt.attempt_number,
                        "status": attempt.status.value if hasattr(attempt.status, "value") else attempt.status,
                        "started_at": attempt.started_at,
                        "finished_at": attempt.finished_at,
                        "error_message": attempt.error_message,
                    }
                    for attempt in sorted(
                        job.attempts_log,
                        key=lambda item: item.attempt_number,
                    )
                ],
            }
            for job in jobs
        ]
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve publishing history",
        ) from exc





def enforce_generate_rate_limit(request: Request):
    redis_url = os.getenv("REDIS_URL")
    if not redis_url:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Generation service temporarily unavailable",
        )

    client = Redis.from_url(redis_url, socket_connect_timeout=2)
    try:
        client.ping()
        ip = request.client.host if request.client else "unknown"
        key = f"postgate:rate-limit:generate:{ip}"
        count = client.incr(key)
        if count == 1:
            client.expire(key, 60)
        if count > 10:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Generation rate limit exceeded. Try again in one minute.",
            )
    except HTTPException:
        raise
    except RedisError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Generation service temporarily unavailable",
        ) from exc
    finally:
        client.close()


@app.post(
    "/api/generate",
    response_model=GenerateResponse,
    status_code=status.HTTP_201_CREATED,
)
def generate_content(
    request: GenerateRequest,
    db: Session = Depends(get_db),
    _: None = Depends(enforce_generate_rate_limit),
):
    try:
        reviewer = login_as_demo_reviewer(db)
        post, version, content = generate_and_save_draft(
            db, request, owner_id=reviewer.id
        )

        return GenerateResponse(
            post_id=str(post.id),
            version_id=str(version.id),
            version_number=version.version_number,
            content=content,
            status=post.status.value,
        )

    except BusinessNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except GeminiTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=str(exc),
        ) from exc

    except (GeminiGenerationError, InvalidGenerationOutputError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to save generated content",
        ) from exc

@app.post(
    "/api/posts/{post_id}/versions",
    response_model=PostVersionResponse,
    status_code=status.HTTP_201_CREATED,
)
def edit_post_version(
    post_id: str,
    request: PostEditRequest,
    db: Session = Depends(get_db),
):

    try:
        version = create_edited_version(db, UUID(post_id), request)
        return version
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid post ID",
        ) from exc
    except PostNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create edited version",
        ) from exc


@app.post(
    "/api/posts/{post_id}/versions/regenerate",
    response_model=PostVersionResponse,
    status_code=status.HTTP_201_CREATED,
)
def regenerate_version(
    post_id: str,
    request: GenerateRequest,
    db: Session = Depends(get_db),
):

    try:
        version = regenerate_post_version(db, UUID(post_id), request)
        return version
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid post ID",
        ) from exc
    except PostNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except VersionBusinessMismatchError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except GeminiTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=str(exc),
        ) from exc
    except (GeminiGenerationError, InvalidGenerationOutputError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to regenerate post version",
        ) from exc


@app.post(
    "/api/approvals",
    response_model=ApprovalResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_approval_decision(
    request: ApprovalRequest,
    db: Session = Depends(get_db),
):
    try:
        return record_approval_decision(db, request)
    except VersionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except FlaggedVersionCannotBeApprovedError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to record approval decision",
        ) from exc

@app.post(
    "/api/auth/demo",
    response_model=DemoLoginResponse,
)
def demo_login(db: Session = Depends(get_db)):
    try:
        return login_as_demo_reviewer(db)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to start demo session",
        ) from exc


@app.post(
    "/api/publish",
    response_model=list[PublishJobResponse],
    status_code=status.HTTP_202_ACCEPTED,
)
def publish_now(
    request: PublishRequest,
    db: Session = Depends(get_db),
):
    try:
        jobs = create_immediate_publish_jobs(db, request)
        return jobs
    except PublishVersionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except VersionNotApprovedError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except InvalidPublishPlatformsError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create publishing jobs",
        ) from exc


@app.post(
    "/api/publish/{job_id}/retry",
    response_model=PublishJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def retry_publish(
    job_id: UUID,
    db: Session = Depends(get_db),
):
    try:
        return retry_publish_job(db, job_id)
    except PublishJobNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except PublishJobNotRetryableError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except VersionNotApprovedError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retry publishing job",
        ) from exc


@app.post(
    "/api/publish/schedule",
    response_model=list[PublishJobResponse],
    status_code=status.HTTP_201_CREATED,
)
def schedule_publish(
    request: ScheduleRequest,
    db: Session = Depends(get_db),
):
    try:
        return create_scheduled_publish_jobs(db, request)
    except InvalidScheduleTimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except PublishVersionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except VersionNotApprovedError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except InvalidPublishPlatformsError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except PublishQueueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to schedule publishing jobs",
        ) from exc
