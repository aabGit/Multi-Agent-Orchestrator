"""JWT access + refresh tokens (OAuth2-style).

Access token: short-lived, sent as Bearer. Refresh token: longer, rotated.
Demo users are configured through environment variables (`AUTH_USERNAME`, `AUTH_PASSWORD`,
`GUEST_USERNAME`, `GUEST_PASSWORD`). Do not hardcode real credentials in source.
This is not Google login — it is the OAuth2 resource-owner password + refresh grants.
RBAC is a JWT ``role`` claim: admin | user. Not Okta.
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Literal

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from orchestrator.config import get_settings
from orchestrator.redis_store import pop_refresh, save_refresh

Role = Literal["admin", "user"]

_bearer = HTTPBearer(auto_error=False)


@dataclass
class TokenPair:
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = 900


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _encode(payload: dict, ttl: timedelta) -> str:
    settings = get_settings()
    body = {**payload, "exp": _now() + ttl, "iat": _now()}
    return jwt.encode(body, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def demo_users() -> dict[str, tuple[str, Role]]:
    """username -> (password, role).

    Credentials are taken from environment-backed settings. If the
    admin or guest credentials are not configured, they are not
    provided here so a deploy must supply them via environment
    variables (see .env.example).
    """
    settings = get_settings()
    users: dict[str, tuple[str, Role]] = {}
    # Add admin only when configured
    if settings.auth_username and settings.auth_password:
        admin = settings.auth_username.strip().lower()
        users[admin] = (settings.auth_password, "admin")
    # Add guest only when configured
    guest_name = (settings.guest_username or "guest").strip().lower()
    if settings.guest_password:
        users[guest_name] = (settings.guest_password, "user")
    return users


def role_for(username: str) -> Role:
    row = demo_users().get(username.strip().lower())
    if row:
        return row[1]
    return "user"


def issue_tokens(username: str) -> TokenPair:
    settings = get_settings()
    name = username.strip().lower()
    role = role_for(name)
    access = _encode(
        {"sub": name, "typ": "access", "role": role},
        timedelta(minutes=settings.access_token_minutes),
    )
    jti = secrets.token_urlsafe(24)
    refresh = _encode(
        {"sub": name, "typ": "refresh", "jti": jti, "role": role},
        timedelta(days=settings.refresh_token_days),
    )
    save_refresh(jti, name, settings.refresh_token_days * 86400)
    return TokenPair(access_token=access, refresh_token=refresh, expires_in=settings.access_token_minutes * 60)


def decode_access(token: str) -> dict:
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired access token") from exc
    if payload.get("typ") != "access" or not payload.get("sub"):
        raise HTTPException(status_code=401, detail="Not an access token")
    if payload.get("role") not in ("admin", "user"):
        payload["role"] = role_for(str(payload["sub"]))
    return payload


def verify_access(token: str) -> str:
    return str(decode_access(token)["sub"])


def rotate_refresh(refresh_token: str) -> TokenPair:
    settings = get_settings()
    try:
        payload = jwt.decode(
            refresh_token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token") from exc
    if payload.get("typ") != "refresh":
        raise HTTPException(status_code=401, detail="Not a refresh token")
    jti = payload.get("jti")
    if not jti:
        raise HTTPException(status_code=401, detail="Refresh token already used or unknown")
    stored_user = pop_refresh(str(jti))
    if not stored_user:
        raise HTTPException(status_code=401, detail="Refresh token already used or unknown")
    return issue_tokens(str(payload["sub"]))


def check_password(username: str, password: str) -> bool:
    row = demo_users().get(username.strip().lower())
    return bool(row and password == row[0])


def current_payload(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> dict:
    if creds is None or creds.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Missing Bearer token")
    return decode_access(creds.credentials)


def current_user(payload: dict = Depends(current_payload)) -> str:
    return str(payload["sub"])


def require_admin(payload: dict = Depends(current_payload)) -> str:
    if payload.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin only")
    return str(payload["sub"])
