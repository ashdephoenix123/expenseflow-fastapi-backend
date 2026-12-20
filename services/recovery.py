from urllib.parse import urlencode
import hashlib
import logging
import secrets

from botocore.exceptions import ClientError
from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from database import SessionLocal
from schemas.recovery import ResetPasswordRequest
from services.auth import password_hasher

logger = logging.getLogger(__name__)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def send_reset_link(email: str, link: str, sender: str, region: str) -> None:
    import boto3
    from botocore.config import Config

    client = boto3.client("ses", region_name=region, config=Config(
        connect_timeout=3, read_timeout=5, retries={"total_max_attempts": 1},
    ))
    client.send_email(
        Source=sender,
        Destination={"ToAddresses": [email]},
        Message={
            "Subject": {"Data": "Reset your ExpenseFlow password"},
            "Body": {"Text": {"Data": (
                f"Open ExpenseFlow to reset your password:\n\n{link}\n\n"
                "This link expires in 15 minutes. If you didn't request it, ignore this email."
            )}},
        },
    )


def request_reset(email: str, base_url: str, sender: str, region: str) -> None:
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
                link = base_url + "?" + urlencode({"token": token})
                send_reset_link(recipient, link, sender, region)
    except SQLAlchemyError:
        logger.error("Database unavailable while requesting a password reset")
    except ClientError as exc:
        error = exc.response.get("Error", {})
        message = error.get("Message", "").lower()
        reason = "Check the SES sending status in this region"
        if "not verified" in message:
            # SES lists failed identities after the colon. Log their roles, not addresses.
            identities = {item.strip() for item in message.partition(":")[2].split(",")}
            roles = [role for role, address in (("sender", sender), ("recipient", email))
                     if address.lower() in identities]
            reason = "Unverified SES identity: " + (" and ".join(roles) or "check sender and recipient")
        logger.error("Password-reset delivery failed (%s, region=%s, request_id=%s). %s",
                     error.get("Code"), region, exc.response.get("ResponseMetadata", {}).get("RequestId"),
                     reason)
    except Exception as exc:
        # Provider errors can include the recipient. Log only the exception type.
        logger.error("Password-reset delivery failed (%s)", type(exc).__name__)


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
                reset_token_hash = NULL, reset_requested_at = NULL, updated_at = CURRENT_TIMESTAMP
            WHERE id = :user_id
        """), {
            "user_id": user_id,
            "password_hash": password_hasher.hash(body.new_password.get_secret_value()),
        })
        db.execute(text("DELETE FROM public.refresh_sessions WHERE user_id = :user_id"),
                   {"user_id": user_id})
