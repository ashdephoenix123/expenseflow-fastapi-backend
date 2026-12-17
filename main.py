import email
import os

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from database import get_db
from starlette import status
from pydantic import BaseModel, Field, EmailStr, SecretStr
from uuid import UUID
from pwdlib import PasswordHash
import jwt
from datetime import datetime, timezone, timedelta
from sqlalchemy.exc import SQLAlchemyError

load_dotenv()

app = FastAPI(title="Expenseflow API")
password_hasher = PasswordHash.recommended()

SUPABASE_URL = os.environ["SUPABASE_URL"].rstrip("/")
SUPABASE_KEY = os.environ["SUPABASE_PUBLISHABLE_KEY"]
JWT_SECRET_KEY = os.environ["JWT_SECRET_KEY"]
DUMMY_PASSWORD_HASH = password_hasher.hash("dummy-login-password")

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

@app.get('/health')
def health():
    return {"status": 'ok'}

@app.get('/health/db')
def db_health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1")).scalar_one()
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        ) from exc
    
    return {"status": "ok", "database": "connected"}


@app.post('/auth/signup', response_model=SignUpResponse, status_code=status.HTTP_201_CREATED)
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

@app.post('/auth/login', response_model=LoginResponse)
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

@app.get('/users', response_model=list[SignUpResponse])
def get_users(db: Session = Depends(get_db)):
    users = db.execute(text("SELECT id, name, email FROM public.users")).mappings().all()
    return users