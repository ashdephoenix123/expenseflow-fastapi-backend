from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from schemas.profile import AvatarResponse
from services.avatars import avatar_key, avatar_storage, prepare_avatar, signed_avatar_url


def get_me(user_id: UUID, db: Session):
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


def put_avatar(user_id: UUID, upload: tuple[str, bytes], db: Session):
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


def delete_me(user_id: UUID, db: Session) -> None:
    with db.begin():
        deleted = db.execute(text("DELETE FROM public.users WHERE id = :id RETURNING avatar_url"),
                             {"id": user_id}).mappings().one_or_none()
        if deleted is None:
            raise HTTPException(401, "User no longer exists")
        if deleted["avatar_url"] == avatar_key(user_id):
            with avatar_storage() as (s3, bucket):
                s3.delete_object(Bucket=bucket, Key=deleted["avatar_url"])
