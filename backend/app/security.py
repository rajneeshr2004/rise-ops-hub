"""Small signed-token authentication helpers for the RISE admin prototype."""

import base64
import hashlib
import hmac
import json
import os
import time
from typing import Any

ACCESS_TOKEN_TTL_SECONDS = 60 * 60


def _secret_key() -> bytes:
    secret = os.getenv("AUTH_SECRET_KEY", "").strip()
    if len(secret) < 32:
        raise RuntimeError(
            "AUTH_SECRET_KEY is not configured or is shorter than 32 characters."
        )
    return secret.encode("utf-8")


def admin_credentials_configured() -> bool:
    return bool(
        os.getenv("ADMIN_USERNAME", "").strip()
        and os.getenv("ADMIN_PASSWORD", "")
        and len(os.getenv("AUTH_SECRET_KEY", "").strip()) >= 32
    )


def authenticate_admin(username: str, password: str) -> bool:
    configured_username = os.getenv("ADMIN_USERNAME", "").strip()
    configured_password = os.getenv("ADMIN_PASSWORD", "")

    if not configured_username or not configured_password:
        return False

    username_matches = hmac.compare_digest(
        username.encode("utf-8"), configured_username.encode("utf-8")
    )
    password_matches = hmac.compare_digest(
        password.encode("utf-8"), configured_password.encode("utf-8")
    )
    return username_matches and password_matches


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64url_decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def create_access_token(username: str) -> str:
    now = int(time.time())
    payload = {
        "sub": username,
        "role": "admin",
        "iat": now,
        "exp": now + ACCESS_TOKEN_TTL_SECONDS,
    }
    encoded_payload = _b64url_encode(
        json.dumps(payload, separators=(",", ":")).encode("utf-8")
    )
    signature = hmac.new(
        _secret_key(), encoded_payload.encode("ascii"), hashlib.sha256
    ).digest()
    return f"{encoded_payload}.{_b64url_encode(signature)}"


def verify_access_token(token: str) -> dict[str, Any] | None:
    try:
        encoded_payload, supplied_signature = token.split(".", 1)
        expected_signature = hmac.new(
            _secret_key(), encoded_payload.encode("ascii"), hashlib.sha256
        ).digest()
        supplied_signature_bytes = _b64url_decode(supplied_signature)

        if not hmac.compare_digest(expected_signature, supplied_signature_bytes):
            return None

        payload = json.loads(_b64url_decode(encoded_payload).decode("utf-8"))
        if not isinstance(payload, dict):
            return None
        if payload.get("role") != "admin":
            return None
        if not isinstance(payload.get("sub"), str) or not payload["sub"].strip():
            return None
        if not isinstance(payload.get("exp"), int) or payload["exp"] <= int(time.time()):
            return None
        return payload
    except (ValueError, TypeError, KeyError, json.JSONDecodeError, RuntimeError):
        return None
