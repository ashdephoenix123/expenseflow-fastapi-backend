from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from dependencies import current_user_id

router = APIRouter(prefix="/categories", tags=["Categories"])


class CategoryCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str = Field(min_length=1)


class CategoryResponse(BaseModel):
    id: UUID
    name: str
    user_id: UUID | None
    is_default: bool
    created_at: datetime


@router.get("/default", response_model=list[CategoryResponse])
def get_default_categories(db: Session = Depends(get_db)):
    return db.execute(text("""
        SELECT id, name, user_id, is_default, created_at
        FROM public.categories
        WHERE is_default
        ORDER BY lower(name), id
    """)).mappings().all()


@router.get("", response_model=list[CategoryResponse])
def get_categories(
    user_id: UUID = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    return db.execute(
        text("""
            SELECT id, name, user_id, is_default, created_at
            FROM public.categories
            WHERE is_default OR user_id = :user_id
            ORDER BY is_default DESC, lower(name), id
        """),
        {"user_id": user_id},
    ).mappings().all()


@router.post("", response_model=CategoryResponse, status_code=201)
def create_category(
    body: CategoryCreate,
    user_id: UUID = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    try:
        with db.begin():
            category = db.execute(
                text("""
                    INSERT INTO public.categories (name, user_id)
                    SELECT :name, :user_id
                    WHERE NOT EXISTS (
                        SELECT 1 FROM public.categories
                        WHERE is_default AND lower(name) = lower(:name)
                    )
                    ON CONFLICT (user_id, lower(name)) WHERE NOT is_default DO NOTHING
                    RETURNING id, name, user_id, is_default, created_at
                """),
                {"name": body.name, "user_id": user_id},
            ).mappings().one_or_none()
    except IntegrityError as exc:
        if exc.orig.diag.constraint_name == "categories_user_id_fkey":
            raise HTTPException(401, "User no longer exists") from exc
        raise

    if category is None:
        raise HTTPException(409, "A category with this name already exists")
    return category


@router.delete("/{category_id}", status_code=204)
def delete_category(
    category_id: UUID,
    user_id: UUID = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    with db.begin():
        deleted_id = db.scalar(
            text("""
                DELETE FROM public.categories
                WHERE id = :category_id AND user_id = :user_id AND NOT is_default
                RETURNING id
            """),
            {"category_id": category_id, "user_id": user_id},
        )
        if deleted_id is None:
            raise HTTPException(404, "Category not found")
