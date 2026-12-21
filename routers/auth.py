from fastapi import APIRouter, BackgroundTasks, Depends, Response
from sqlalchemy.orm import Session
from starlette import status

from database import get_db
from schemas.auth import (
    SignUpRequest, SignUpResponse, LoginRequest, LoginResponse, RefreshRequest,
    ResendVerificationRequest, VerifyEmailRequest,
)
from services import auth, verification
from services.email_links import email_link_config
from services.email_pages import email_page

router = APIRouter(
    prefix='/auth',
    tags=["Auth"]
)


@router.post('/signup', response_model=SignUpResponse, status_code=status.HTTP_201_CREATED)
def signup(body: SignUpRequest, background: BackgroundTasks, db: Session = Depends(get_db)):
    config = email_link_config("EMAIL_VERIFICATION_URL")
    user = auth.signup(body, db)
    background.add_task(verification.request_verification, user["email"], config)
    return user


@router.post("/resend-verification", status_code=202)
def resend_verification(body: ResendVerificationRequest, background: BackgroundTasks):
    config = email_link_config("EMAIL_VERIFICATION_URL")
    background.add_task(verification.request_verification, str(body.email).lower(), config)
    return {"message": "If verification is needed, we will send a new verification link."}


@router.get("/verify-email", include_in_schema=False)
def verify_email_page():
    return email_page("verify")


@router.post("/verify-email", status_code=204)
def verify_email(body: VerifyEmailRequest, db: Session = Depends(get_db)) -> Response:
    verification.verify_email(body, db)
    return Response(status_code=204)


@router.post('/login', response_model=LoginResponse)
def login(body: LoginRequest, db: Session = Depends(get_db)):
    return auth.login(body, db)


@router.post("/refresh", response_model=LoginResponse)
def refresh(body: RefreshRequest, db: Session = Depends(get_db)):
    return auth.refresh(body, db)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    body: RefreshRequest,
    db: Session = Depends(get_db),
) -> Response:
    auth.logout(body, db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
