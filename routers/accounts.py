from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from dependencies import current_user_id

router = APIRouter(prefix="/accounts", tags=["Accounts"])


class AccountCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str = Field(min_length=1)


def lock_account_owner(db: Session, user_id: UUID):
    # Serialize operations that decide which account is primary.
    user = db.scalar(
        text("SELECT id FROM public.users WHERE id = :user_id FOR UPDATE"),
        {"user_id": user_id},
    )
    if user is None:
        raise HTTPException(401, "User no longer exists")


@router.post("", status_code=201)
def create_account(
    body: AccountCreate,
    user_id: UUID = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    with db.begin():
        lock_account_owner(db, user_id)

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


@router.patch("/{account_id}")
def rename_account(
    account_id: UUID,
    body: AccountCreate,
    user_id: UUID = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    try:
        with db.begin():
            account = db.execute(
                text("""
                    UPDATE public.accounts SET name = :name
                    WHERE id = :account_id AND user_id = :user_id
                    RETURNING id, user_id, name, is_primary, created_at
                """),
                {"account_id": account_id, "user_id": user_id, "name": body.name},
            ).mappings().one_or_none()
    except IntegrityError as exc:
        if exc.orig.diag.constraint_name == "accounts_user_name_key":
            raise HTTPException(409, "An account with this name already exists") from exc
        raise

    if account is None:
        raise HTTPException(404, "Account not found")
    return dict(account)


@router.put("/{account_id}/primary")
def set_primary_account(
    account_id: UUID,
    user_id: UUID = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    params = {"account_id": account_id, "user_id": user_id}
    with db.begin():
        lock_account_owner(db, user_id)
        db.execute(
            text("""
                UPDATE public.accounts SET is_primary = false
                WHERE user_id = :user_id AND is_primary AND id <> :account_id
            """),
            params,
        )
        account = db.execute(
            text("""
                UPDATE public.accounts SET is_primary = true
                WHERE id = :account_id AND user_id = :user_id
                RETURNING id, user_id, name, is_primary, created_at
            """),
            params,
        ).mappings().one_or_none()
        if account is None:
            raise HTTPException(404, "Account not found")

    return dict(account)


@router.delete("/{account_id}", status_code=204)
def delete_account(
    account_id: UUID,
    user_id: UUID = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    with db.begin():
        lock_account_owner(db, user_id)
        was_primary = db.scalar(
            text("""
                DELETE FROM public.accounts
                WHERE id = :account_id AND user_id = :user_id
                RETURNING is_primary
            """),
            {"account_id": account_id, "user_id": user_id},
        )
        if was_primary is None:
            raise HTTPException(404, "Account not found")
        if was_primary:
            db.execute(
                text("""
                    UPDATE public.accounts SET is_primary = true
                    WHERE id = (
                        SELECT id FROM public.accounts WHERE user_id = :user_id
                        ORDER BY name, id LIMIT 1
                    )
                """),
                {"user_id": user_id},
            )
