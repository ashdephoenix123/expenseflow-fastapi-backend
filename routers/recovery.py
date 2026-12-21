from fastapi import APIRouter, BackgroundTasks, Depends, Response
from sqlalchemy.orm import Session

from database import get_db
from schemas.recovery import ForgotPasswordRequest, ResetPasswordRequest
from services import recovery
from services.email_links import email_link_config
from services.email_pages import email_page

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/forgot-password", status_code=202)
def forgot_password(body: ForgotPasswordRequest, background: BackgroundTasks):
    config = email_link_config("PASSWORD_RESET_URL")
    background.add_task(recovery.request_reset, str(body.email).lower(), config)
    return {"message": "If an account exists for this email, we will send a password-reset link."}


@router.get("/reset-password", include_in_schema=False)
def reset_password_page():
    return email_page("reset")


@router.post("/reset-password", status_code=204)
def reset_password(body: ResetPasswordRequest, db: Session = Depends(get_db)) -> Response:
    recovery.reset_password(body, db)
    return Response(status_code=204)
