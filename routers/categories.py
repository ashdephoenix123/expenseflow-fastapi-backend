from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import get_db
from dependencies import current_user_id
from schemas.categories import CategoryCreate, CategoryResponse
from services import categories

router = APIRouter(prefix="/categories", tags=["Categories"])


@router.get("/default", response_model=list[CategoryResponse])
def get_default_categories(db: Session = Depends(get_db)):
    return categories.get_default_categories(db)


@router.get("", response_model=list[CategoryResponse])
def get_categories(
    user_id: UUID = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    return categories.get_categories(user_id, db)


@router.post("", response_model=CategoryResponse, status_code=201)
def create_category(
    body: CategoryCreate,
    user_id: UUID = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    return categories.create_category(body, user_id, db)


@router.delete("/{category_id}", status_code=204)
def delete_category(
    category_id: UUID,
    user_id: UUID = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    return categories.delete_category(category_id, user_id, db)
