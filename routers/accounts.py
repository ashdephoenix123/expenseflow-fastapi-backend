from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from database import get_db
from dependencies import current_user_id

router = APIRouter(prefix="/accounts", tags=["Accounts"])


class AccountCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str = Field(min_length=1)


@router.post("", status_code=201)
def create_account(
    body: AccountCreate,
    user_id: UUID = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    with db.begin():
        # Serialize creates for this user so only the first account becomes primary.
        user = db.scalar(
            text("SELECT id FROM public.users WHERE id = :user_id FOR UPDATE"),
            {"user_id": user_id},
        )
        if user is None:
            raise HTTPException(401, "User no longer exists")

        account = db.execute(
            text("""
                INSERT INTO public.accounts (user_id, name, is_primary)
                VALUES (
                    :user_id,
                    :name,
                    NOT EXISTS (
                        SELECT 1 FROM public.accounts WHERE user_id = :user_id
                    )
                )
                ON CONFLICT (user_id, name) DO NOTHING
                RETURNING id, user_id, name, is_primary, created_at
            """),
            {"user_id": user_id, "name": body.name},
        ).mappings().one_or_none()

        if account is None:
            raise HTTPException(409, "An account with this name already exists")

    return dict(account)


@router.get("")
def get_accounts(
    user_id: UUID = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    accounts = db.execute(
        text("""
            SELECT id, user_id, name, is_primary, created_at
            FROM public.accounts
            WHERE user_id = :user_id
            ORDER BY is_primary DESC, name, id
        """),
        {"user_id": user_id},
    ).mappings().all()

    return [dict(account) for account in accounts]