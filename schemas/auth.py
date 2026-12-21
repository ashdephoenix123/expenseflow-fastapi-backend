from uuid import UUID

from pydantic import BaseModel, Field, EmailStr, SecretStr


class SignUpRequest(BaseModel):
    name: str | None = Field(default=None, max_length=100)
    email: EmailStr = Field(max_length=255)
    password: SecretStr = Field(min_length=8, max_length=128)


class SignUpResponse(BaseModel):
    id: UUID
    name: str | None
    email: str
    email_verified: bool = False


class ResendVerificationRequest(BaseModel):
    email: EmailStr = Field(max_length=255)


class VerifyEmailRequest(BaseModel):
    token: SecretStr = Field(min_length=43, max_length=43)
    password: SecretStr = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr = Field(max_length=255)
    password: SecretStr = Field(max_length=128)


class LoginResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: SecretStr
