from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session
from starlette import status

from database import get_db
from schemas.auth import SignUpRequest, SignUpResponse, LoginRequest, LoginResponse, RefreshRequest
from services import auth

router = APIRouter(
    prefix='/auth',
    tags=["Auth"]
)


@router.post('/signup', response_model=SignUpResponse, status_code=status.HTTP_201_CREATED)
def signup(body: SignUpRequest, db: Session = Depends(get_db)):
    return auth.signup(body, db)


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
