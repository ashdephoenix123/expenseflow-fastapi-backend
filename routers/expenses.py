from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from database import get_db
from dependencies import current_user_id
from schemas.expenses import ExpenseCreate, ExpenseUpdate, ExpenseResponse
from services import expenses

router = APIRouter(prefix="/expenses", tags=["Expenses"])


@router.post("", response_model=ExpenseResponse, status_code=201)
def create_expense(
    body: ExpenseCreate,
    user_id: UUID = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    return expenses.create_expense(body, user_id, db)


@router.get("", response_model=list[ExpenseResponse])
def get_expenses(
    day: date | None = Query(None, alias="date"),
    month: str | None = Query(None, pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$"),
    is_reminder: bool | None = None,
    user_id: UUID = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    return expenses.get_expenses(day, month, is_reminder, user_id, db)


@router.patch("/{expense_id}", response_model=ExpenseResponse)
def update_expense(
    expense_id: UUID,
    body: ExpenseUpdate,
    user_id: UUID = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    return expenses.update_expense(expense_id, body, user_id, db)


@router.delete("/{expense_id}", status_code=204)
def delete_expense(
    expense_id: UUID,
    user_id: UUID = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    return expenses.delete_expense(expense_id, user_id, db)
