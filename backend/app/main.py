import os

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.core.dependencies import get_db
from app.schemas.generation import GenerateRequest, GenerateResponse
from app.services.generation import (
    BusinessNotFoundError,
    GeminiGenerationError,
    GeminiTimeoutError,
    InvalidGenerationOutputError,
    generate_and_save_draft,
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


@app.post(
    "/api/generate",
    response_model=GenerateResponse,
    status_code=status.HTTP_201_CREATED,
)
def generate_content(
    request: GenerateRequest,
    db: Session = Depends(get_db),
):
    try:
        post, version, content = generate_and_save_draft(db, request)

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
