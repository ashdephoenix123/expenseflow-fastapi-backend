from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from schemas.budgets import BudgetUpdate


def get_budgets(user_id: UUID, db: Session):
    return db.execute(
        text("""
            SELECT id, user_id, month_key, amount, created_at, updated_at
            FROM public.monthly_budgets
            WHERE user_id = :user_id
            ORDER BY month_key
        """),
        {"user_id": user_id},
    ).mappings().all()


def set_budget(month_key: str, body: BudgetUpdate, user_id: UUID, db: Session):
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
