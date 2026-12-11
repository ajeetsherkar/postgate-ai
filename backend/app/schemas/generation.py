from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.entities import Platform


class GenerateRequest(BaseModel):
    business_id: UUID
    topic: str = Field(min_length=3, max_length=500)
    objective: str = Field(default="engagement", max_length=120)
    platforms: list[Platform] = Field(min_length=1, max_length=2)
    additional_context: str | None = Field(default=None, max_length=2000)


class ClaimWarning(BaseModel):
    claim: str
    reason: str
    severity: Literal["low", "medium", "high"] = "medium"
    supported_by_verified_fact: bool = False


class GeneratedContent(BaseModel):
    caption: str = Field(min_length=1, max_length=5000)
    hashtags: list[str] = Field(default_factory=list, max_length=30)
    call_to_action: str | None = Field(default=None, max_length=500)
    claim_warnings: list[ClaimWarning] = Field(default_factory=list)
    requires_human_review: bool = True
    validation_passed: bool = False


class GenerateResponse(BaseModel):
    post_id: str
    version_id: str
    version_number: int
    content: GeneratedContent
    status: str = "draft"
