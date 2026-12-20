"""
ILLAM Backend - 3D House Design Alternatives, Versioning & Approval
backend/app/platform/designs.py

Enforces immutable approved versions: once a design is Approved, it
cannot be mutated in place. Any modification creates a new Draft version
referencing parent_version_id, preserving full revision history.
"""

from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.auth.deps import CurrentUser, get_current_user
from app.db import create_notification, dumps, get_conn, loads, log_audit, utc_now_iso
from app.projects.repository import NotFoundError
from app.projects.routers import _repo as _project_repo

router = APIRouter(prefix="/api/v1", tags=["designs"])


class DesignCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=120)
    style: str = "Contemporary"
    land_area_sqft: Optional[float] = None
    built_up_sqft: Optional[float] = None
    floors: int = Field(default=1, ge=1, le=5)
    bedrooms: int = Field(default=2, ge=0, le=12)
    bathrooms: int = Field(default=2, ge=0, le=12)
    parking: int = Field(default=0, ge=0, le=6)
    balcony: int = Field(default=0, ge=0, le=6)
    layout: dict = Field(default_factory=dict)
    exterior: dict = Field(default_factory=dict)
    estimated_cost: Optional[float] = None
    parent_version_id: Optional[str] = None
    revision_note: str = ""


class DesignUpdate(BaseModel):
    title: Optional[str] = None
    style: Optional[str] = None
    built_up_sqft: Optional[float] = None
    floors: Optional[int] = Field(default=None, ge=1, le=5)
    bedrooms: Optional[int] = Field(default=None, ge=0, le=12)
    bathrooms: Optional[int] = Field(default=None, ge=0, le=12)
    parking: Optional[int] = Field(default=None, ge=0, le=6)
    balcony: Optional[int] = Field(default=None, ge=0, le=6)
    layout: Optional[dict] = None
    exterior: Optional[dict] = None
    estimated_cost: Optional[float] = None
    revision_note: Optional[str] = None


def _require_project_access(project_id: str, user: CurrentUser, require_owner: bool = False):
    try:
        project = _project_repo.get_project(project_id)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Project not found.")
    if user.role == "admin":
        return project
    if project.owner_user_id == user.user_id:
        return project
    if require_owner:
        raise HTTPException(status_code=403, detail="Only the project owner may perform this action.")
    # Assigned professionals can view
    assignments = _project_repo.list_assignments_for_project(project_id)
    if any(a.resource_id == user.user_id for a in assignments):
        return project
    raise HTTPException(status_code=403, detail="You do not have access to this project.")


def _row_to_design(row) -> dict:
    return {
        "design_id": row["design_id"],
        "project_id": row["project_id"],
        "version_number": row["version_number"],
        "title": row["title"],
        "style": row["style"],
        "land_area_sqft": row["land_area_sqft"],
        "built_up_sqft": row["built_up_sqft"],
        "floors": row["floors"],
        "bedrooms": row["bedrooms"],
        "bathrooms": row["bathrooms"],
        "parking": row["parking"],
        "balcony": row["balcony"],
        "layout": loads(row["layout_json"], {}),
        "exterior": loads(row["exterior_json"], {}),
        "estimated_cost": row["estimated_cost"],
        "is_favorite": bool(row["is_favorite"]),
        "status": row["status"],
        "approved_by": row["approved_by"],
        "approved_at": row["approved_at"],
        "parent_version_id": row["parent_version_id"],
        "revision_note": row["revision_note"] or "",
        "created_by": row["created_by"],
        "created_at": row["created_at"],
    }


@router.get("/projects/{project_id}/designs")
def list_designs(project_id: str, user: CurrentUser = Depends(get_current_user)):
    _require_project_access(project_id, user, require_owner=False)
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM house_designs WHERE project_id = ? ORDER BY version_number DESC, created_at DESC",
            (project_id,),
        ).fetchall()
    return [_row_to_design(r) for r in rows]


@router.post("/projects/{project_id}/designs", status_code=status.HTTP_201_CREATED)
def create_design(project_id: str, payload: DesignCreate, user: CurrentUser = Depends(get_current_user)):
    _require_project_access(project_id, user, require_owner=True)
    design_id = str(uuid.uuid4())
    now_iso = utc_now_iso()
    with get_conn() as conn:
        max_ver = conn.execute(
            "SELECT COALESCE(MAX(version_number), 0) AS v FROM house_designs WHERE project_id = ?",
            (project_id,),
        ).fetchone()["v"]
        ver = int(max_ver) + 1
        conn.execute(
            """INSERT INTO house_designs (
                design_id, project_id, version_number, title, style, land_area_sqft, built_up_sqft,
                floors, bedrooms, bathrooms, parking, balcony, layout_json, exterior_json,
                estimated_cost, is_favorite, status, approved_by, approved_at, parent_version_id,
                revision_note, created_by, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 'Draft', NULL, NULL, ?, ?, ?, ?)""",
            (
                design_id, project_id, ver, payload.title.strip(), payload.style,
                payload.land_area_sqft, payload.built_up_sqft, payload.floors,
                payload.bedrooms, payload.bathrooms, payload.parking, payload.balcony,
                dumps(payload.layout), dumps(payload.exterior), payload.estimated_cost,
                payload.parent_version_id, payload.revision_note, user.user_id, now_iso,
            ),
        )
        row = conn.execute("SELECT * FROM house_designs WHERE design_id = ?", (design_id,)).fetchone()
    log_audit(user.user_id, "design.create", "house_design", design_id, {"project_id": project_id, "version": ver})
    return _row_to_design(row)


@router.patch("/designs/{design_id}")
def update_design(design_id: str, payload: DesignUpdate, user: CurrentUser = Depends(get_current_user)):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM house_designs WHERE design_id = ?", (design_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Design not found.")
    _require_project_access(row["project_id"], user, require_owner=True)
    if row["status"] == "Approved":
        raise HTTPException(
            status_code=409,
            detail="Approved designs are immutable. Create a new revision version to make changes.",
        )

    updates = payload.model_dump(exclude_unset=True)
    field_map = {
        "title": ("title", lambda v: v.strip()),
        "style": ("style", lambda v: v),
        "built_up_sqft": ("built_up_sqft", lambda v: v),
        "floors": ("floors", lambda v: v),
        "bedrooms": ("bedrooms", lambda v: v),
        "bathrooms": ("bathrooms", lambda v: v),
        "parking": ("parking", lambda v: v),
        "balcony": ("balcony", lambda v: v),
        "layout": ("layout_json", dumps),
        "exterior": ("exterior_json", dumps),
        "estimated_cost": ("estimated_cost", lambda v: v),
        "revision_note": ("revision_note", lambda v: v),
    }
    sets = []
    params = []
    for key, val in updates.items():
        if key in field_map:
            col, conv = field_map[key]
            sets.append(f"{col} = ?")
            params.append(conv(val))
    if sets:
        params.append(design_id)
        with get_conn() as conn:
            conn.execute(f"UPDATE house_designs SET {', '.join(sets)} WHERE design_id = ?", params)
            row = conn.execute("SELECT * FROM house_designs WHERE design_id = ?", (design_id,)).fetchone()
    return _row_to_design(row)


@router.post("/designs/{design_id}/favorite")
def toggle_favorite(design_id: str, user: CurrentUser = Depends(get_current_user)):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM house_designs WHERE design_id = ?", (design_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Design not found.")
        _require_project_access(row["project_id"], user, require_owner=True)
        next_val = 0 if row["is_favorite"] else 1
        conn.execute("UPDATE house_designs SET is_favorite = ? WHERE design_id = ?", (next_val, design_id))
        row = conn.execute("SELECT * FROM house_designs WHERE design_id = ?", (design_id,)).fetchone()
    return _row_to_design(row)


@router.post("/designs/{design_id}/approve")
def approve_design(design_id: str, user: CurrentUser = Depends(get_current_user)):
    now_iso = utc_now_iso()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM house_designs WHERE design_id = ?", (design_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Design not found.")
        _require_project_access(row["project_id"], user, require_owner=True)
        # Supersede any prior approved version for this project
        conn.execute(
            "UPDATE house_designs SET status = 'Superseded' WHERE project_id = ? AND status = 'Approved'",
            (row["project_id"],),
        )
        conn.execute(
            "UPDATE house_designs SET status = 'Approved', approved_by = ?, approved_at = ? WHERE design_id = ?",
            (user.user_id, now_iso, design_id),
        )
        updated = conn.execute("SELECT * FROM house_designs WHERE design_id = ?", (design_id,)).fetchone()
    log_audit(user.user_id, "design.approve", "house_design", design_id, {"project_id": row["project_id"], "version": row["version_number"]})
    create_notification(
        user.user_id,
        "Design Approved",
        f"Design '{row['title']}' (v{row['version_number']}) is locked as the approved reference.",
    )
    return _row_to_design(updated)
