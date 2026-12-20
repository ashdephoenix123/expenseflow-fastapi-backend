from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import get_db
from dependencies import current_user_id
from schemas.accounts import AccountCreate
from services import accounts

router = APIRouter(prefix="/accounts", tags=["Accounts"])


@router.post("", status_code=201)
def create_account(
    body: AccountCreate,
    user_id: UUID = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    return accounts.create_account(body, user_id, db)


@router.get("")
def get_accounts(
    user_id: UUID = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    return accounts.get_accounts(user_id, db)


@router.patch("/{account_id}")
def rename_account(
    account_id: UUID,
    body: AccountCreate,
    user_id: UUID = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    return accounts.rename_account(account_id, body, user_id, db)


@router.put("/{account_id}/primary")
def set_primary_account(
    account_id: UUID,
    user_id: UUID = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    return accounts.set_primary_account(account_id, user_id, db)


@router.delete("/{account_id}", status_code=204)
def delete_account(
    account_id: UUID,
    user_id: UUID = Depends(current_user_id),
    db: Session = Depends(get_db),
):
    return accounts.delete_account(account_id, user_id, db)
