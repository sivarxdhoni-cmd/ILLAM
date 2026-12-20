"""
ILLAM Backend - Shared Authentication Dependencies
backend/app/auth/deps.py

Single source of truth for CurrentUser, get_current_user,
get_optional_user, and role-based access enforcement across ALL routers.
Never trusts client-supplied x_user_id or x_user_role query params.
"""

from __future__ import annotations

from typing import Optional

from fastapi import Depends, Header, HTTPException, status

from app.auth.security import decode_access_token
from app.db import get_conn


class CurrentUser:
    def __init__(self, user_id: str, role: str, email: str = "", full_name: str = ""):
        self.user_id = user_id
        self.role = role
        self.email = email
        self.full_name = full_name


def _extract_bearer(authorization: Optional[str]) -> Optional[str]:
    if not authorization:
        return None
    parts = authorization.strip().split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    return parts[1].strip() or None


def get_optional_user(
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
) -> Optional[CurrentUser]:
    token = _extract_bearer(authorization)
    if not token:
        return None
    payload = decode_access_token(token)
    if not payload or not payload.get("sub"):
        return None
    with get_conn() as conn:
        row = conn.execute(
            "SELECT user_id, email, full_name, role, is_active FROM users WHERE user_id = ?",
            (payload["sub"],),
        ).fetchone()
    if not row or not row["is_active"]:
        return None
    return CurrentUser(
        user_id=row["user_id"],
        role=row["role"],
        email=row["email"],
        full_name=row["full_name"],
    )


def get_current_user(
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
) -> CurrentUser:
    user = get_optional_user(authorization)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please log in.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def require_roles(*allowed_roles: str):
    def _checker(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission for this action.",
            )
        return user

    return _checker
