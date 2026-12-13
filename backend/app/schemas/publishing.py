from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.entities import Platform


class PublishRequest(BaseModel):
    post_version_id: UUID
    platforms: list[Platform] = Field(min_length=1, max_length=2)


class ScheduleRequest(PublishRequest):
    scheduled_at: datetime

    @field_validator("scheduled_at")
    @classmethod
    def require_timezone_aware_datetime(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("scheduled_at must include a timezone offset")
        return value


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


class JobAttemptResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    attempt_number: int
    status: str
    started_at: datetime
    finished_at: datetime | None
    error_message: str | None


class PublishJobHistoryResponse(PublishJobResponse):
    attempts_log: list[JobAttemptResponse] = []
