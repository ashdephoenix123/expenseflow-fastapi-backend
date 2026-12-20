from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path
from sqlalchemy.orm import Session

from database import get_db
from dependencies import current_user_id
from schemas.budgets import BudgetUpdate, BudgetResponse
from services import budgets

router = APIRouter(prefix="/budgets", tags=["Budgets"])


@router.get("", response_model=list[BudgetResponse])
def get_budgets(
    user_id: UUID = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    """Return saved months in order for the mobile app's budget fallback."""
    return budgets.get_budgets(user_id, db)


@router.put("/{month_key}", response_model=BudgetResponse)
def set_budget(
    month_key: Annotated[str, Path(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")],
    body: BudgetUpdate,
    user_id: UUID = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    return budgets.set_budget(month_key, body, user_id, db)
