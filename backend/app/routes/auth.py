"""Administrator login endpoints."""

import os

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field

from app.security import (
    ACCESS_TOKEN_TTL_SECONDS,
    admin_credentials_configured,
    authenticate_admin,
    create_access_token,
    verify_access_token,
)

router = APIRouter(prefix="/api/auth", tags=["Administrator Authentication"])


class AdminLoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=200)


class AdminLoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    username: str


@router.post("/login", response_model=AdminLoginResponse)
def admin_login(credentials: AdminLoginRequest):
    if not admin_credentials_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Administrator login is not configured. Set ADMIN_USERNAME, "
                "ADMIN_PASSWORD and a 32-character AUTH_SECRET_KEY."
            ),
        )

    if not authenticate_admin(credentials.username, credentials.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect administrator username or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_access_token(credentials.username)
    return AdminLoginResponse(
        access_token=token,
        expires_in=ACCESS_TOKEN_TTL_SECONDS,
        username=credentials.username,
    )


@router.get("/me")
def current_admin(request: Request):
    authorization = request.headers.get("Authorization", "")
    scheme, _, token = authorization.partition(" ")
    payload = verify_access_token(token) if scheme.lower() == "bearer" else None

    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Administrator session is missing or expired.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return {"username": payload["sub"], "role": "admin"}
