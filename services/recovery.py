import logging
import secrets

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from database import SessionLocal
from schemas.recovery import ResetPasswordRequest
from services.auth import password_hasher
from services.email_links import EmailLinkConfig, log_delivery_failure, send_email, token_hash

logger = logging.getLogger(__name__)


def request_reset(email: str, config: EmailLinkConfig) -> None:
    token = secrets.token_urlsafe(32)
    try:
        with SessionLocal.begin() as db:
            recipient = db.scalar(text("""
                UPDATE public.users
                SET reset_token_hash = :digest, reset_requested_at = statement_timestamp()
                WHERE lower(email) = :email AND (
                    reset_requested_at IS NULL OR
                    reset_requested_at <= statement_timestamp() - INTERVAL '1 minute'
                )
                RETURNING email
            """), {"digest": token_hash(token), "email": email})
            if recipient is not None:
                send_email(recipient, "Reset your ExpenseFlow password", (
                    f"Open ExpenseFlow to reset your password:\n\n{config.link(token)}\n\n"
                    "This link expires in 15 minutes. If you didn't request it, ignore this email."
                ), config)
    except Exception as exc:
        log_delivery_failure(logger, "Password-reset", exc, email, config)


def reset_password(body: ResetPasswordRequest, db: Session) -> None:
    with db.begin():
        user_id = db.scalar(text("""
            SELECT id FROM public.users
            WHERE reset_token_hash = :digest
                AND reset_requested_at > statement_timestamp() - INTERVAL '15 minutes'
            FOR UPDATE
        """), {"digest": token_hash(body.token.get_secret_value())})
        if user_id is None:
            raise HTTPException(400, "Invalid or expired reset link")
        db.execute(text("""
            UPDATE public.users SET password_hash = :password_hash,
                reset_token_hash = NULL, reset_requested_at = NULL,
                email_verified_at = COALESCE(email_verified_at, CURRENT_TIMESTAMP),
                verification_token_hash = NULL, verification_requested_at = NULL,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = :user_id
        """), {
            "user_id": user_id,
            "password_hash": password_hasher.hash(body.new_password.get_secret_value()),
        })
        db.execute(text("DELETE FROM public.refresh_sessions WHERE user_id = :user_id"),
                   {"user_id": user_id})
