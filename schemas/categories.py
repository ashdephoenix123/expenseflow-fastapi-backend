from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CategoryCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str = Field(min_length=1)


class CategoryResponse(BaseModel):
    id: UUID
    name: str
    user_id: UUID | None
    is_default: bool
    created_at: datetime
