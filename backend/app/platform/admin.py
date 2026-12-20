"""
ILLAM Backend - Admin Dashboard & Verification Router
backend/app/platform/admin.py
"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.auth.deps import CurrentUser, require_roles
from app.db import get_conn
from app.projects.routers import _repo as _project_repo
from app.resources.routers import _repo as _resource_repo

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


@router.get("/overview")
def admin_overview(admin: CurrentUser = Depends(require_roles("admin"))):
    with get_conn() as conn:
        user_count = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
        order_count = conn.execute("SELECT COUNT(*) AS c FROM material_orders").fetchone()["c"]
        design_count = conn.execute("SELECT COUNT(*) AS c FROM house_designs").fetchone()["c"]
        audit_rows = conn.execute(
            "SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT 50"
        ).fetchall()
    return {
        "counts": {
            "users": user_count,
            "projects": len(_project_repo._projects),
            "suppliers": len(_resource_repo.list_suppliers()),
            "engineers": len(_resource_repo.list_engineers()),
            "labour_teams": len(_resource_repo.list_labour_teams()),
            "orders": order_count,
            "designs": design_count,
        },
        "pending_verifications": {
            "suppliers": [
                {"id": s.supplier_id, "name": s.business_name, "status": s.verification_status.value}
                for s in _resource_repo.list_suppliers()
            ],
            "engineers": [
                {"id": e.engineer_id, "name": e.full_name, "status": e.verification_status.value}
                for e in _resource_repo.list_engineers()
            ],
            "labour_teams": [
                {"id": t.team_id, "name": t.team_name, "status": t.verification_status.value}
                for t in _resource_repo.list_labour_teams()
            ],
        },
        "recent_audit_logs": [dict(r) for r in audit_rows],
    }


@router.get("/users")
def list_users(admin: CurrentUser = Depends(require_roles("admin"))):
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT user_id, email, full_name, role, phone, city, is_active, created_at FROM users ORDER BY created_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]
