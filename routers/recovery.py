from urllib.parse import urlsplit
import os

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from database import get_db
from schemas.recovery import ForgotPasswordRequest, ResetPasswordRequest
from services import recovery

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/forgot-password", status_code=202)
def forgot_password(body: ForgotPasswordRequest, background: BackgroundTasks):
    base_url = os.getenv("PASSWORD_RESET_URL", "")
    sender = os.getenv("SES_FROM_EMAIL")
    region = os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION")
    url = urlsplit(base_url)
    if (
        not sender or not region or url.scheme not in {"https", "expenseflow"}
        or not url.netloc or url.query or url.fragment
    ):
        raise HTTPException(503, "Password recovery is not configured")
    background.add_task(recovery.request_reset, str(body.email).lower(), base_url, sender, region)
    return {"message": "If an account exists for this email, we will send a password-reset link."}


@router.post("/reset-password", status_code=204)
def reset_password(body: ResetPasswordRequest, db: Session = Depends(get_db)) -> Response:
    recovery.reset_password(body, db)
    return Response(status_code=204)
