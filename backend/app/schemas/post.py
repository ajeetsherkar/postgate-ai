from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.entities import Platform, PostStatus


class PostVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    post_id: UUID
    version_number: int
    caption: str
    hashtags: list[str]
    call_to_action: str | None
    platforms: list[str]
    claim_check: dict
    created_at: datetime


class PostResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    business_id: UUID
    status: PostStatus
    created_at: datetime
    updated_at: datetime


class PostEditRequest(BaseModel):
    caption: str = Field(min_length=1, max_length=5000)
    hashtags: list[str] = Field(default_factory=list, max_length=30)
    call_to_action: str | None = Field(default=None, max_length=500)
    platforms: list[Platform] = Field(min_length=1, max_length=2)
