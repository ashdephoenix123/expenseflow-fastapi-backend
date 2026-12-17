import os
from datetime import datetime, timezone, timedelta
from starlette import status
from database import get_db
from sqlalchemy import text
from uuid import UUID
from pydantic import BaseModel, Field, EmailStr, SecretStr
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pwdlib import PasswordHash
import jwt

password_hasher = PasswordHash.recommended()
DUMMY_PASSWORD_HASH = password_hasher.hash("dummy-login-password")
JWT_SECRET_KEY = os.environ["JWT_SECRET_KEY"]


router = APIRouter(
    prefix='/auth',
    tags=["Auth"]
)

class SignUpRequest(BaseModel):
    name: str | None = Field(default=None, max_length=100)
    email: EmailStr = Field(max_length=255)
    password: SecretStr = Field(min_length=8, max_length=128)

class SignUpResponse(BaseModel):
    id: UUID
    name: str | None
    email: str

class LoginRequest(BaseModel):
    email: EmailStr = Field(max_length=255)
    password: SecretStr = Field(max_length=128)

class LoginResponse(BaseModel):
   access_token: str
   token_type: str = 'bearer'

@router.post('/signup', response_model=SignUpResponse, status_code=status.HTTP_201_CREATED)
def signup(body: SignUpRequest,db: Session = Depends(get_db)):
    user = db.execute(text(
        """
        INSERT INTO public.users(name, email, password_hash)
        VALUES (:name, :email, :password_hash)
        ON CONFLICT (lower(email)) DO NOTHING
        RETURNING id, name, email
    """
    ), {
        "name": body.name,
        "email": str(body.email).lower(),
        "password_hash": password_hasher.hash(body.password.get_secret_value())
    }).mappings().one_or_none()

    if user is None:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email already registered!")

    db.commit()
    return user

@router.post('/login', response_model=LoginResponse)
def login(body: LoginRequest, db: Session = Depends(get_db)):
    user = db.execute(
        text("""
            SELECT id, password_hash
            FROM public.users
            WHERE lower(email) = :email
        """),
        {"email": str(body.email).lower()},
    ).mappings().one_or_none()

    # Perform a password check even when the email is unknown.
    stored_hash = user["password_hash"] if user else DUMMY_PASSWORD_HASH
    password_valid = password_hasher.verify(
        body.password.get_secret_value(), stored_hash
    )

    if user is None or not password_valid:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {
            "sub": str(user["id"]),
            "iat": now,
            "exp": now + timedelta(minutes=30),
        },
        JWT_SECRET_KEY,
        algorithm="HS256",
    )
    return LoginResponse(access_token=token)
