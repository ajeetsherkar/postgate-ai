from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.entities import Platform


class PublishRequest(BaseModel):
    post_version_id: UUID
    platforms: list[Platform] = Field(min_length=1, max_length=2)


class ScheduleRequest(PublishRequest):
    scheduled_at: datetime


class PublishJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    post_version_id: UUID
    platform: Platform
    status: str
    scheduled_at: datetime | None
    next_run_at: datetime | None
    attempts: int
    external_post_id: str | None
    last_error: str | None
    created_at: datetime
