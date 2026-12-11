from uuid import UUID

from pydantic import BaseModel, ConfigDict


class DemoLoginResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    full_name: str
    is_active: bool
