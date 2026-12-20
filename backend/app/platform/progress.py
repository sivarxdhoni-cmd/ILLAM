"""
ILLAM Backend - Daily Progress Tracking, Budget/Expenses, Design Deviations & Reviews
backend/app/platform/progress.py
"""

from __future__ import annotations

import base64
import os
import uuid
from datetime import date
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.auth.deps import CurrentUser, get_current_user
from app.db import create_notification, get_conn, log_audit, utc_now_iso
from app.projects.repository import NotFoundError
from app.projects.routers import _repo as _project_repo

router = APIRouter(prefix="/api/v1", tags=["progress"])

UPLOAD_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "uploads"
ALLOWED_IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB


class ProgressUpdateCreate(BaseModel):
    stage_id: Optional[str] = None
    report_date: Optional[str] = None
    summary: str = Field(..., min_length=3, max_length=2000)
    completed_activities: str = ""
    pending_activities: str = ""
    labour_count: int = Field(default=0, ge=0, le=500)
    attendance_notes: str = ""
    materials_used: str = ""
    daily_expense: float = Field(default=0.0, ge=0)
    photo_url: Optional[str] = None
    design_deviation_notes: str = ""
    measured_value: str = ""
    engineer_verified: bool = False
    is_significant_deviation: bool = False


class ExpenseCreate(BaseModel):
    stage_id: Optional[str] = None
    category: str = "General"
    description: str = Field(..., min_length=2, max_length=300)
    amount: float = Field(..., gt=0)
    expense_date: Optional[str] = None


class ReviewCreate(BaseModel):
    target_type: str  # engineer | labour_team | supplier
    target_id: str
    project_id: Optional[str] = None
    rating: int = Field(..., ge=1, le=5)
    comment: str = ""


def _check_project_member(project_id: str, user: CurrentUser):
    try:
        project = _project_repo.get_project(project_id)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Project not found.")
    if user.role == "admin" or project.owner_user_id == user.user_id:
        return project
    if user.role in ("engineer", "labour"):
        return project
    raise HTTPException(status_code=403, detail="You do not have access to this project.")


@router.get("/projects/{project_id}/progress")
def list_progress(project_id: str, user: CurrentUser = Depends(get_current_user)):
    _check_project_member(project_id, user)
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM progress_updates WHERE project_id = ? ORDER BY report_date DESC, created_at DESC",
            (project_id,),
        ).fetchall()
    result = []
    for r in rows:
        item = dict(r)
        item["engineer_verified"] = bool(item["engineer_verified"])
        item["is_significant_deviation"] = bool(item["is_significant_deviation"])
        item["customer_acknowledged"] = bool(item["customer_acknowledged"])
        result.append(item)
    return result


@router.post("/projects/{project_id}/progress", status_code=status.HTTP_201_CREATED)
def add_progress(project_id: str, payload: ProgressUpdateCreate, user: CurrentUser = Depends(get_current_user)):
    project = _check_project_member(project_id, user)
    update_id = str(uuid.uuid4())
    rep_date = payload.report_date or date.today().isoformat()
    now_iso = utc_now_iso()
    eng_verified = 1 if (payload.engineer_verified and user.role in ("engineer", "admin")) else 0

    with get_conn() as conn:
        conn.execute(
            """INSERT INTO progress_updates (
                update_id, project_id, stage_id, author_id, author_role, report_date, summary,
                completed_activities, pending_activities, labour_count, attendance_notes,
                materials_used, daily_expense, photo_url, design_deviation_notes,
                measured_value, engineer_verified, is_significant_deviation,
                customer_acknowledged, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)""",
            (
                update_id, project_id, payload.stage_id, user.user_id, user.role, rep_date,
                payload.summary.strip(), payload.completed_activities, payload.pending_activities,
                payload.labour_count, payload.attendance_notes, payload.materials_used,
                payload.daily_expense, payload.photo_url, payload.design_deviation_notes,
                payload.measured_value, eng_verified, 1 if payload.is_significant_deviation else 0,
                now_iso,
            ),
        )
        if payload.daily_expense > 0:
            conn.execute(
                """INSERT INTO expenses (expense_id, project_id, stage_id, category, description, amount, expense_date, recorded_by, created_at)
                   VALUES (?, ?, ?, 'Daily Site', ?, ?, ?, ?, ?)""",
                (str(uuid.uuid4()), project_id, payload.stage_id, f"Progress log ({rep_date}): {payload.summary[:80]}", payload.daily_expense, rep_date, user.user_id, now_iso),
            )
        row = conn.execute("SELECT * FROM progress_updates WHERE update_id = ?", (update_id,)).fetchone()

    if payload.is_significant_deviation:
        create_notification(
            project.owner_user_id,
            "Design Deviation Alert",
            f"A significant deviation was reported on '{project.name}': {payload.design_deviation_notes or payload.summary[:80]}",
        )
    log_audit(user.user_id, "progress.create", "progress_update", update_id, {"project_id": project_id})
    out = dict(row)
    out["engineer_verified"] = bool(out["engineer_verified"])
    out["is_significant_deviation"] = bool(out["is_significant_deviation"])
    out["customer_acknowledged"] = bool(out["customer_acknowledged"])
    return out


class PhotoUploadRequest(BaseModel):
    content_type: str
    data_base64: str


@router.post("/projects/{project_id}/progress/upload-photo")
def upload_progress_photo(
    project_id: str,
    payload: PhotoUploadRequest,
    user: CurrentUser = Depends(get_current_user),
):
    _check_project_member(project_id, user)
    ext = ALLOWED_IMAGE_TYPES.get(payload.content_type.strip().lower())
    if not ext:
        raise HTTPException(status_code=415, detail="Only JPEG, PNG, or WebP images are allowed.")
    raw_b64 = payload.data_base64
    if "," in raw_b64 and raw_b64.startswith("data:"):
        raw_b64 = raw_b64.split(",", 1)[1]
    try:
        content = base64.b64decode(raw_b64, validate=True)
    except Exception:
        raise HTTPException(status_code=422, detail="Invalid base64 image data.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Image exceeds the 5 MB upload limit.")
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = f"{uuid.uuid4().hex}{ext}"
    dest = UPLOAD_DIR / safe_name
    dest.write_bytes(content)
    return {"photo_url": f"/api/v1/uploads/{safe_name}"}


@router.get("/uploads/{filename}")
def get_uploaded_photo(filename: str):
    # Prevent path traversal
    safe_name = os.path.basename(filename)
    path = UPLOAD_DIR / safe_name
    if not path.is_file():
        raise HTTPException(status_code=404, detail="File not found.")
    return FileResponse(path)


@router.get("/projects/{project_id}/budget")
def get_budget_summary(project_id: str, user: CurrentUser = Depends(get_current_user)):
    project = _check_project_member(project_id, user)
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM expenses WHERE project_id = ? ORDER BY expense_date DESC, created_at DESC",
            (project_id,),
        ).fetchall()
    total_spent = round(sum(float(r["amount"]) for r in rows), 2)
    target = float(project.budget or 0.0)
    by_category: dict[str, float] = {}
    for r in rows:
        by_category[r["category"]] = round(by_category.get(r["category"], 0.0) + float(r["amount"]), 2)
    return {
        "project_id": project_id,
        "target_budget": target,
        "total_spent": total_spent,
        "remaining_budget": round(target - total_spent, 2),
        "utilization_percent": round((total_spent / target) * 100, 1) if target > 0 else 0.0,
        "by_category": by_category,
        "expenses": [dict(r) for r in rows],
    }


@router.post("/projects/{project_id}/expenses", status_code=status.HTTP_201_CREATED)
def add_expense(project_id: str, payload: ExpenseCreate, user: CurrentUser = Depends(get_current_user)):
    _check_project_member(project_id, user)
    exp_id = str(uuid.uuid4())
    exp_date = payload.expense_date or date.today().isoformat()
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO expenses (expense_id, project_id, stage_id, category, description, amount, expense_date, recorded_by, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (exp_id, project_id, payload.stage_id, payload.category, payload.description.strip(), payload.amount, exp_date, user.user_id, utc_now_iso()),
        )
        row = conn.execute("SELECT * FROM expenses WHERE expense_id = ?", (exp_id,)).fetchone()
    return dict(row)


@router.post("/reviews", status_code=status.HTTP_201_CREATED)
def create_review(payload: ReviewCreate, user: CurrentUser = Depends(get_current_user)):
    if payload.target_type not in ("engineer", "labour_team", "supplier"):
        raise HTTPException(status_code=422, detail="target_type must be engineer, labour_team, or supplier.")
    rev_id = str(uuid.uuid4())
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO reviews (review_id, target_type, target_id, project_id, reviewer_id, rating, comment, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (rev_id, payload.target_type, payload.target_id, payload.project_id, user.user_id, payload.rating, payload.comment.strip(), utc_now_iso()),
        )
        row = conn.execute("SELECT * FROM reviews WHERE review_id = ?", (rev_id,)).fetchone()
    return dict(row)
