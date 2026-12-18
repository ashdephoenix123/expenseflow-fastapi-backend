from os import environ
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

bearer = HTTPBearer(auto_error=False)


def current_user_id(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> UUID:
    unauthorized = HTTPException(
        status_code=401,
        detail="Invalid or expired access token",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None:
        raise unauthorized

    try:
        payload = jwt.decode(
            credentials.credentials,
            environ["JWT_SECRET_KEY"],
            algorithms=["HS256"],
            options={"require": ["exp", "sub"]},
        )
        # Tokens issued before refresh support had no token_type claim.
        if payload.get("token_type", "access") != "access":
            raise unauthorized
        return UUID(payload["sub"])
    except (jwt.InvalidTokenError, ValueError, TypeError, OverflowError, OSError):
        raise unauthorized from None
