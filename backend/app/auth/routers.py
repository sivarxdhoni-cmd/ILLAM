"""
ILLAM Backend - Auth & Notifications Router
backend/app/auth/routers.py
"""

from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.auth.deps import CurrentUser, get_current_user
from app.auth.security import create_access_token, hash_password, verify_password
from app.db import get_conn, log_audit, utc_now_iso

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

VALID_SELF_REGISTER_ROLES = {"customer", "engineer", "labour", "supplier"}


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=200)
    password: str = Field(..., min_length=6, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=120)
    role: str = "customer"
    phone: str = ""
    city: str = ""


class LoginRequest(BaseModel):
    email: str
    password: str


def _user_dict(row) -> dict:
    return {
        "user_id": row["user_id"],
        "email": row["email"],
        "full_name": row["full_name"],
        "role": row["role"],
        "phone": row["phone"] or "",
        "city": row["city"] or "",
        "created_at": row["created_at"],
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest):
    email = payload.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(status_code=422, detail="Please enter a valid email address.")
    role = payload.role.strip().lower()
    if role not in VALID_SELF_REGISTER_ROLES:
        raise HTTPException(
            status_code=422,
            detail=f"Role must be one of: {', '.join(sorted(VALID_SELF_REGISTER_ROLES))}.",
        )
    user_id = str(uuid.uuid4())
    now_iso = utc_now_iso()
    pw_hash = hash_password(payload.password)

    with get_conn() as conn:
        existing = conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            raise HTTPException(status_code=409, detail="An account with this email already exists.")
        conn.execute(
            """INSERT INTO users (user_id, email, full_name, password_hash, role, phone, city, is_active, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?)""",
            (user_id, email, payload.full_name.strip(), pw_hash, role, payload.phone.strip(), payload.city.strip(), now_iso, now_iso),
        )
        row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()

    log_audit(user_id, "user.register", "user", user_id, {"role": role, "email": email})
    token = create_access_token(user_id, role, email, payload.full_name.strip())
    return {"access_token": token, "token_type": "bearer", "user": _user_dict(row)}


@router.post("/login")
def login(payload: LoginRequest):
    email = payload.email.strip().lower()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    if not row or not row["is_active"] or not verify_password(payload.password, row["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    log_audit(row["user_id"], "user.login", "user", row["user_id"])
    token = create_access_token(row["user_id"], row["role"], row["email"], row["full_name"])
    return {"access_token": token, "token_type": "bearer", "user": _user_dict(row)}


@router.get("/me")
def get_me(user: CurrentUser = Depends(get_current_user)):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user.user_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="User not found.")
    return _user_dict(row)


@router.get("/notifications")
def list_notifications(user: CurrentUser = Depends(get_current_user)):
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC LIMIT 50",
            (user.user_id,),
        ).fetchall()
    return [dict(r) for r in rows]


@router.patch("/notifications/{notification_id}/read")
def mark_notification_read(notification_id: str, user: CurrentUser = Depends(get_current_user)):
    with get_conn() as conn:
        res = conn.execute(
            "UPDATE notifications SET is_read = 1 WHERE notification_id = ? AND user_id = ?",
            (notification_id, user.user_id),
        )
        if res.rowcount == 0:
            raise HTTPException(status_code=404, detail="Notification not found.")
    return {"ok": True}
