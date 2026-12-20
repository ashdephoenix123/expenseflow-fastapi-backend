from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from database import get_db
from dependencies import current_user_id
from services.avatars import (
    IMAGE_TYPES, avatar_key, avatar_storage, prepare_avatar, read_avatar, signed_avatar_url,
)

router = APIRouter(prefix="/me", tags=["Profile"])


class ProfileResponse(BaseModel):
    id: UUID
    name: str | None
    email: str
    avatar_url: str | None = None


@router.get("", response_model=ProfileResponse)
def get_me(user_id: UUID = Depends(current_user_id), db: Session = Depends(get_db)):
    user = db.execute(
        text("SELECT id, name, email, avatar_url FROM public.users WHERE id = :id"),
        {"id": user_id},
    ).mappings().one_or_none()
    if user is None:
        raise HTTPException(401, "User no longer exists")
    profile = dict(user)
    if profile["avatar_url"] == avatar_key(user_id):
        with avatar_storage() as (s3, bucket):
            profile["avatar_url"] = signed_avatar_url(s3, bucket, profile["avatar_url"])
    return profile


class AvatarResponse(BaseModel):
    avatar_url: str


@router.put(
    "/avatar", response_model=AvatarResponse,
    openapi_extra={"requestBody": {"required": True, "content": {
        media_type: {"schema": {"type": "string", "format": "binary"}}
        for media_type in IMAGE_TYPES
    }}},
)
def put_avatar(
    user_id: UUID = Depends(current_user_id),
    upload: tuple[str, bytes] = Depends(read_avatar),
    db: Session = Depends(get_db),
):
    """Upload the image bytes as the request body and return a temporary display URL."""
    photo = prepare_avatar(*upload)
    key = avatar_key(user_id)
    with avatar_storage() as (s3, bucket), db.begin():
        # Updating first locks the user row until the S3 write succeeds, including on replacement.
        owner = db.scalar(text("""
            UPDATE public.users SET avatar_url = :key, updated_at = CURRENT_TIMESTAMP
            WHERE id = :id RETURNING id
        """), {"key": key, "id": user_id})
        if owner is None:
            raise HTTPException(401, "User no longer exists")
        url = signed_avatar_url(s3, bucket, key)
        s3.put_object(Bucket=bucket, Key=key, Body=photo, ContentType="image/webp",
                      CacheControl="private, no-store")
    return AvatarResponse(avatar_url=url)


@router.delete("", status_code=204)
def delete_me(user_id: UUID = Depends(current_user_id), db: Session = Depends(get_db)) -> Response:
    with db.begin():
        deleted = db.execute(text("DELETE FROM public.users WHERE id = :id RETURNING avatar_url"),
                             {"id": user_id}).mappings().one_or_none()
        if deleted is None:
            raise HTTPException(401, "User no longer exists")
        if deleted["avatar_url"] == avatar_key(user_id):
            with avatar_storage() as (s3, bucket):
                s3.delete_object(Bucket=bucket, Key=deleted["avatar_url"])
    return Response(status_code=204)
