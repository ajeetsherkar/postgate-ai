from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class BusinessCreate(BaseModel):
    name: str = Field(min_length=2, max_length=180)
    industry: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=3000)
    target_audience: str | None = Field(default=None, max_length=1000)
    brand_tone: str = Field(default="professional", max_length=80)


class BusinessResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    owner_id: UUID
    name: str
    industry: str
    description: str | None
    target_audience: str | None
    brand_tone: str
    created_at: datetime


class BusinessFactCreate(BaseModel):
    fact: str = Field(min_length=3, max_length=2000)
    source: str | None = Field(default=None, max_length=500)


class BusinessFactResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    business_id: UUID
    fact: str
    source: str | None
    is_verified: bool
    verified_at: datetime | None
    created_at: datetime
