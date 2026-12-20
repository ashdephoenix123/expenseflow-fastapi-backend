from calendar import monthrange
from datetime import date
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from schemas.expenses import ExpenseCreate, ExpenseUpdate


def create_expense(body: ExpenseCreate, user_id: UUID, db: Session):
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


def get_expenses(
    day: date | None,
    month: str | None,
    is_reminder: bool | None,
    user_id: UUID,
    db: Session,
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


def update_expense(expense_id: UUID, body: ExpenseUpdate, user_id: UUID, db: Session):
    if not body:
        raise HTTPException(422, "Supply at least one field to update")

    with db.begin():
        if "account_id" in body:
            account = db.scalar(
                text("""
                    SELECT id FROM public.accounts
                    WHERE id = :account_id AND user_id = :user_id
                    FOR KEY SHARE
                """),
                {"account_id": body["account_id"], "user_id": user_id},
            )
            if account is None:
                raise HTTPException(404, "Account not found")

        # ExpenseUpdate forbids unknown keys, so only editable columns reach SET.
        assignments = ", ".join(f"{field} = :{field}" for field in body)
        expense = db.execute(
            text(f"""
                UPDATE public.expenses SET {assignments}
                WHERE id = :expense_id AND user_id = :user_id
                RETURNING id, user_id, account_id, amount, category,
                          spent_on, note, is_reminder, created_at
            """),
            {**body, "expense_id": expense_id, "user_id": user_id},
        ).mappings().one_or_none()
        if expense is None:
            raise HTTPException(404, "Expense not found")
    return expense


def delete_expense(expense_id: UUID, user_id: UUID, db: Session):
    with db.begin():
        deleted_id = db.scalar(
            text("""
                DELETE FROM public.expenses
                WHERE id = :expense_id AND user_id = :user_id
                RETURNING id
            """),
            {"expense_id": expense_id, "user_id": user_id},
        )
        if deleted_id is None:
            raise HTTPException(404, "Expense not found")
