from uuid import UUID

from pydantic import BaseModel


class ProfileResponse(BaseModel):
    id: UUID
    name: str | None
    email: str
    avatar_url: str | None = None


class AvatarResponse(BaseModel):
    avatar_url: str
