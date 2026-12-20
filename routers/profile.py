from uuid import UUID

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from database import get_db
from dependencies import current_user_id
from schemas.profile import ProfileResponse, AvatarResponse
from services import profile
from services.avatars import IMAGE_TYPES, read_avatar

router = APIRouter(prefix="/me", tags=["Profile"])


@router.get("", response_model=ProfileResponse)
def get_me(user_id: UUID = Depends(current_user_id), db: Session = Depends(get_db)):
    return profile.get_me(user_id, db)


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
    return profile.put_avatar(user_id, upload, db)


@router.delete("", status_code=204)
def delete_me(user_id: UUID = Depends(current_user_id), db: Session = Depends(get_db)) -> Response:
    profile.delete_me(user_id, db)
    return Response(status_code=204)
