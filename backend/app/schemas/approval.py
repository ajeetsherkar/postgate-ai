from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.entities import ApprovalStatus


class ApprovalRequest(BaseModel):
    post_version_id: UUID
    status: ApprovalStatus
    comment: str | None = Field(default=None, max_length=1000)


class ApprovalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    post_version_id: UUID
    reviewer_id: UUID
    status: ApprovalStatus
    comment: str | None
    created_at: datetime
