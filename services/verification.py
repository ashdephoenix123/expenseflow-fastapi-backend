import logging
import secrets

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from database import SessionLocal
from schemas.auth import VerifyEmailRequest
from services.auth import password_hasher
from services.email_links import EmailLinkConfig, log_delivery_failure, send_email, token_hash

logger = logging.getLogger("uvicorn.error")


def request_verification(email: str, config: EmailLinkConfig) -> None:
    token = secrets.token_urlsafe(32)
    try:
        with SessionLocal.begin() as db:
            recipient = db.scalar(text("""
                UPDATE public.users
                SET verification_token_hash = :digest, verification_requested_at = statement_timestamp()
                WHERE lower(email) = :email AND email_verified_at IS NULL AND (
                    verification_requested_at IS NULL OR
                    verification_requested_at <= statement_timestamp() - INTERVAL '1 minute'
                )
                RETURNING email
            """), {"digest": token_hash(token), "email": email})
            if recipient is None:
                logger.info("Email-verification skipped: no pending account eligible for resend (60-second cooldown).")
                return
            message_id = send_email(recipient, "Verify your ExpenseFlow email", (
                f"Verify the email address for your new ExpenseFlow account:\n\n{config.link(token)}\n\n"
                "The link expires in 24 hours. You will need the password you chose when signing up. "
                "If you didn't create this account, do not verify it. You can ignore this email."
            ), config)
        logger.info("Email-verification accepted by SES (region=%s, message_id=%s)", config.region, message_id)
    except SQLAlchemyError as exc:
        state = getattr(getattr(exc, "orig", None), "sqlstate", None)
        if state == "42703":
            logger.error("Email-verification database column missing. Check migration 008_add_email_verification.sql.")
        else:
            logger.error("Email-verification database failure (%s, SQLSTATE=%s)", type(exc).__name__, state)
    except Exception as exc:
        log_delivery_failure(logger, "Email-verification", exc, email, config)


def verify_email(body: VerifyEmailRequest, db: Session) -> None:
    with db.begin():
        user = db.execute(text("""
            SELECT id, password_hash FROM public.users
            WHERE verification_token_hash = :digest AND email_verified_at IS NULL
                AND verification_requested_at > statement_timestamp() - INTERVAL '24 hours'
            FOR UPDATE
        """), {"digest": token_hash(body.token.get_secret_value())}).mappings().one_or_none()
        if user is None:
            raise HTTPException(400, "Invalid or expired verification link")
        # Mailbox ownership alone must not approve a password chosen by someone else.
        if not password_hasher.verify(body.password.get_secret_value(), user["password_hash"]):
            raise HTTPException(400, "Incorrect signup password")
        db.execute(text("""
            UPDATE public.users SET email_verified_at = CURRENT_TIMESTAMP,
                verification_token_hash = NULL, verification_requested_at = NULL,
                reset_token_hash = NULL, reset_requested_at = NULL, updated_at = CURRENT_TIMESTAMP
            WHERE id = :id
        """), {"id": user["id"]})
        db.execute(text("DELETE FROM public.refresh_sessions WHERE user_id = :id"), {"id": user["id"]})
