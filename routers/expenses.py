from calendar import monthrange
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from database import get_db
from dependencies import current_user_id

router = APIRouter(prefix="/expenses", tags=["Expenses"])


class ExpenseCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    account_id: UUID
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    category: str = Field(min_length=1)
    spent_on: date
    note: str | None = None
    is_reminder: bool = False


class ExpenseResponse(BaseModel):
    id: UUID
    user_id: UUID
    account_id: UUID | None
    amount: float
    category: str
    spent_on: date
    note: str | None
    is_reminder: bool
    created_at: datetime


@router.post("", response_model=ExpenseResponse, status_code=201)
def create_expense(
    body: ExpenseCreate,
    user_id: UUID = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    with db.begin():
        # Insert only when the selected account belongs to the signed-in user.
        expense = db.execute(
            text("""
                INSERT INTO public.expenses
                    (user_id, account_id, amount, category, spent_on, note, is_reminder)
                SELECT
                    a.user_id, a.id, :amount, :category, :spent_on, :note, :is_reminder
                FROM public.accounts AS a
                WHERE a.id = :account_id AND a.user_id = :user_id
                FOR KEY SHARE OF a
                RETURNING id, user_id, account_id, amount, category,
                          spent_on, note, is_reminder, created_at
            """),
            {**body.model_dump(), "user_id": user_id},
        ).mappings().one_or_none()

        if expense is None:
            raise HTTPException(404, "Account not found")

    return expense


@router.get("", response_model=list[ExpenseResponse])
def get_expenses(
    day: date | None = Query(None, alias="date"),
    month: str | None = Query(None, pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$"),
    is_reminder: bool | None = None,
    user_id: UUID = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    if day and month:
        raise HTTPException(422, "Choose either date or month")

    filters = ["user_id = :user_id"]
    params = {"user_id": user_id}

    if day:
        filters.append("spent_on = :day")
        params["day"] = day

    if month:
        year, month_number = map(int, month.split("-"))
        if year == 0:
            raise HTTPException(422, "Year must be at least 0001")

        filters.append("spent_on BETWEEN :start_day AND :end_day")
        params["start_day"] = date(year, month_number, 1)
        params["end_day"] = date(year, month_number, monthrange(year, month_number)[1])

    if is_reminder is not None:
        filters.append("is_reminder = :is_reminder")
        params["is_reminder"] = is_reminder

    where = " AND ".join(filters)
    return db.execute(
        text(f"""
            SELECT id, user_id, account_id, amount, category,
                   spent_on, note, is_reminder, created_at
            FROM public.expenses
            WHERE {where}
            ORDER BY spent_on DESC, created_at DESC, id DESC
        """),
        params,
    ).mappings().all()