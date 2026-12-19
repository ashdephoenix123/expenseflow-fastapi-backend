from datetime import datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from database import get_db
from dependencies import current_user_id

router = APIRouter(prefix="/budgets", tags=["Budgets"])


class BudgetUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount: Decimal = Field(ge=0, max_digits=12, decimal_places=2)


class BudgetResponse(BaseModel):
    id: UUID
    user_id: UUID
    month_key: str
    amount: float
    created_at: datetime
    updated_at: datetime


@router.get("", response_model=list[BudgetResponse])
def get_budgets(
    user_id: UUID = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    """Return saved months in order for the mobile app's budget fallback."""
    return db.execute(
        text("""
            SELECT id, user_id, month_key, amount, created_at, updated_at
            FROM public.monthly_budgets
            WHERE user_id = :user_id
            ORDER BY month_key
        """),
        {"user_id": user_id},
    ).mappings().all()


@router.put("/{month_key}", response_model=BudgetResponse)
def set_budget(
    month_key: Annotated[str, Path(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")],
    body: BudgetUpdate,
    user_id: UUID = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    if month_key.startswith("0000"):
        raise HTTPException(422, "Year must be at least 0001")

    with db.begin():
        budget = db.execute(
            text("""
                INSERT INTO public.monthly_budgets (user_id, month_key, amount)
                SELECT id, :month_key, :amount FROM public.users WHERE id = :user_id
                FOR KEY SHARE
                ON CONFLICT (user_id, month_key) DO UPDATE
                SET amount = EXCLUDED.amount, updated_at = EXCLUDED.updated_at
                RETURNING id, user_id, month_key, amount, created_at, updated_at
            """),
            {"user_id": user_id, "month_key": month_key, "amount": body.amount},
        ).mappings().one_or_none()
        if budget is None:
            raise HTTPException(401, "User no longer exists")
    return budget
