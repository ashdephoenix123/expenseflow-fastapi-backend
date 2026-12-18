from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from database import get_db
from dependencies import current_user_id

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
    return user


@router.delete("", status_code=204)
def delete_me(user_id: UUID = Depends(current_user_id), db: Session = Depends(get_db)) -> Response:
    with db.begin():
        deleted = db.scalar(text("DELETE FROM public.users WHERE id = :id RETURNING id"),
                            {"id": user_id})
        if deleted is None:
            raise HTTPException(401, "User no longer exists")
    return Response(status_code=204)
