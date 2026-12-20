from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from schemas.categories import CategoryCreate


def get_default_categories(db: Session):
    return db.execute(text("""
        SELECT id, name, user_id, is_default, created_at
        FROM public.categories
        WHERE is_default
        ORDER BY lower(name), id
    """)).mappings().all()


def get_categories(user_id: UUID, db: Session):
    return db.execute(
        text("""
            SELECT id, name, user_id, is_default, created_at
            FROM public.categories
            WHERE is_default OR user_id = :user_id
            ORDER BY is_default DESC, lower(name), id
        """),
        {"user_id": user_id},
    ).mappings().all()


def create_category(body: CategoryCreate, user_id: UUID, db: Session):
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


def delete_category(category_id: UUID, user_id: UUID, db: Session):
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
