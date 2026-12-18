import os
from datetime import datetime, timezone, timedelta
from starlette import status
from database import get_db
from sqlalchemy import text
from uuid import UUID, uuid4
from pydantic import BaseModel, Field, EmailStr, SecretStr
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session
from pwdlib import PasswordHash
import jwt

password_hasher = PasswordHash.recommended()
DUMMY_PASSWORD_HASH = password_hasher.hash("dummy-login-password")
JWT_SECRET_KEY = os.environ["JWT_SECRET_KEY"]
ACCESS_TOKEN_LIFETIME = timedelta(minutes=15)
REFRESH_SESSION_LIFETIME = timedelta(days=30)
REFRESH_AUDIENCE = "expenseflow:refresh"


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
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: SecretStr


def issue_tokens(user_id: UUID | str, session_id: str, generation: int, expires_at: datetime) -> LoginResponse:
    now = datetime.now(timezone.utc)
    common = {"sub": str(user_id), "iat": now}
    access = jwt.encode(
        {**common, "token_type": "access", "jti": str(uuid4()), "exp": now + ACCESS_TOKEN_LIFETIME},
        JWT_SECRET_KEY, algorithm="HS256",
    )
    refresh = jwt.encode(
        {
            **common, "aud": REFRESH_AUDIENCE, "token_type": "refresh",
            "sid": session_id, "generation": generation, "exp": expires_at,
        },
        JWT_SECRET_KEY, algorithm="HS256",
    )
    return LoginResponse(access_token=access, refresh_token=refresh)


def refresh_claims(body: RefreshRequest) -> dict:
    try:
        claims = jwt.decode(
            body.refresh_token.get_secret_value(), JWT_SECRET_KEY,
            algorithms=["HS256"], audience=REFRESH_AUDIENCE,
            options={"require": ["sub", "exp", "sid", "generation", "token_type"]},
        )
        if claims["token_type"] != "refresh":
            raise jwt.InvalidTokenError
        return claims
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Invalid or expired refresh token") from None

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
            FOR SHARE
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

    session_id = str(uuid4())
    expires_at = datetime.now(timezone.utc) + REFRESH_SESSION_LIFETIME
    db.execute(text("DELETE FROM public.refresh_sessions WHERE expires_at <= CURRENT_TIMESTAMP"))
    db.execute(
        text("""
            INSERT INTO public.refresh_sessions (id, user_id, expires_at)
            VALUES (:id, :user_id, :expires_at)
        """),
        {"id": session_id, "user_id": user["id"], "expires_at": expires_at},
    )
    tokens = issue_tokens(user["id"], session_id, 0, expires_at)
    db.commit()
    return tokens


@router.post("/refresh", response_model=LoginResponse)
def refresh(body: RefreshRequest, db: Session = Depends(get_db)):
    claims = refresh_claims(body)
    with db.begin():
        generation = db.scalar(
            text("""
                UPDATE public.refresh_sessions SET generation = generation + 1
                WHERE id = :sid AND user_id = :sub AND generation = :generation
                    AND expires_at > CURRENT_TIMESTAMP
                RETURNING generation
            """),
            claims,
        )
        if generation is None:
            # Reuse of a spent refresh token ends this login session.
            delete_refresh_session(db, claims)
        else:
            expires_at = datetime.fromtimestamp(claims["exp"], timezone.utc)
            return issue_tokens(claims["sub"], claims["sid"], generation, expires_at)
    raise HTTPException(401, "Refresh session ended. Log in again.")


def delete_refresh_session(db: Session, claims: dict) -> None:
    db.execute(
        text("DELETE FROM public.refresh_sessions WHERE id = :sid AND user_id = :sub"),
        claims,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    body: RefreshRequest,
    db: Session = Depends(get_db),
) -> Response:
    claims = refresh_claims(body)
    with db.begin():
        delete_refresh_session(db, claims)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
