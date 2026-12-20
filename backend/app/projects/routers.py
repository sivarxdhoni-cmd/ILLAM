"""
ILLAM Backend - Project & Stage Router
backend/app/projects/routers.py

Follows app/resources/routers.py's exact conventions (same CurrentUser
placeholder auth pattern, same error-mapping style). Deliberately a
SEPARATE router/prefix from resources - does not touch or duplicate any
Day 9-13 resource-discovery code.
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from datetime import date as _date

from .models import ConstructionStage, Dimensions, Project, ProjectStatus, ProjectType, StageStatus
from .repository import AssignmentConflictError, AuthorizationError, NotFoundError, ProjectRepository, ValidationError
from .scheduling import ScheduleValidationError
from .schemas import ProjectCreate, ProjectUpdate, StageStatusUpdate, StageScheduleUpdate, AssignmentCreate
from app.resources.routers import _repo as _resource_repo
from app.resources.repository import NotFoundError as ResourceNotFoundError


class CurrentUser:
    def __init__(self, user_id: str, role: str):
        self.user_id = user_id
        self.role = role


def get_current_user(
    x_user_id: str = Query(..., alias="x_user_id"),
    x_user_role: str = Query("user", alias="x_user_role"),
) -> CurrentUser:
    """Same placeholder-auth caveat as app/resources/routers.py - not a
    real auth system, replace before deployment."""
    return CurrentUser(user_id=x_user_id, role=x_user_role)


router = APIRouter(prefix="/api/v1")
_repo = ProjectRepository()


def _project_to_dict(p: Project) -> dict:
    return {
        "project_id": p.project_id, "owner_user_id": p.owner_user_id, "name": p.name,
        "project_type": p.project_type.value, "location": p.location,
        "dimensions": {
            "plot_length_ft": p.dimensions.plot_length_ft, "plot_width_ft": p.dimensions.plot_width_ft,
            "built_up_length_ft": p.dimensions.built_up_length_ft,
            "built_up_width_ft": p.dimensions.built_up_width_ft, "floors": p.dimensions.floors,
        },
        "bedrooms": p.bedrooms, "required_spaces": p.required_spaces,
        "construction_requirements": p.construction_requirements, "budget": p.budget,
        "timeline_months": p.timeline_months, "special_requirements": p.special_requirements,
        "status": p.status.value, "created_at": p.created_at.isoformat(), "updated_at": p.updated_at.isoformat(),
    }


def _stage_to_dict(s: ConstructionStage) -> dict:
    return {
        "stage_id": s.stage_id, "project_id": s.project_id, "name": s.name,
        "sequence_order": s.sequence_order, "status": s.status.value,
        "planned_start": s.planned_start.isoformat() if s.planned_start else None,
        "planned_end": s.planned_end.isoformat() if s.planned_end else None,
        "actual_start": s.actual_start.isoformat() if s.actual_start else None,
        "actual_end": s.actual_end.isoformat() if s.actual_end else None,
        "duration_days": (s.planned_end - s.planned_start).days if s.planned_start and s.planned_end else None,
        "depends_on_stage_ids": s.depends_on_stage_ids,
        "required_specialization": s.required_specialization,
        "required_labour_skill": s.required_labour_skill,
        "required_materials": s.required_materials, "notes": s.notes,
    }


@router.post("/projects", status_code=201)
def create_project(payload: ProjectCreate, user: CurrentUser = Depends(get_current_user)):
    try:
        project_type = ProjectType(payload.project_type)
    except ValueError:
        raise HTTPException(status_code=422, detail=f"Unknown project_type: {payload.project_type}")

    project = Project(
        name=payload.name, project_type=project_type, location=payload.location,
        dimensions=Dimensions(**payload.dimensions.model_dump()),
        bedrooms=payload.bedrooms, required_spaces=payload.required_spaces,
        construction_requirements=payload.construction_requirements, budget=payload.budget,
        timeline_months=payload.timeline_months, special_requirements=payload.special_requirements,
    )
    try:
        created = _repo.create_project(project, acting_user_id=user.user_id)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return _project_to_dict(created)


@router.get("/projects/{project_id}")
def get_project(project_id: str):
    try:
        return _project_to_dict(_repo.get_project(project_id))
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Project not found")


@router.get("/projects")
def list_projects(owner: str = Query(...)):
    return [_project_to_dict(p) for p in _repo.list_projects_for_owner(owner)]


@router.patch("/projects/{project_id}")
def update_project(project_id: str, payload: ProjectUpdate, user: CurrentUser = Depends(get_current_user)):
    updates = payload.model_dump(exclude_unset=True)
    if "status" in updates:
        try:
            updates["status"] = ProjectStatus(updates["status"])
        except ValueError:
            raise HTTPException(status_code=422, detail=f"Unknown status: {updates['status']}")
    try:
        updated = _repo.update_project(project_id, updates, acting_user_id=user.user_id)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Project not found")
    except AuthorizationError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return _project_to_dict(updated)


@router.get("/projects/{project_id}/stages")
def list_stages(project_id: str):
    try:
        stages = _repo.list_stages_for_project(project_id)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Project not found")
    return [_stage_to_dict(s) for s in stages]


@router.get("/projects/{project_id}/current-stage")
def get_current_stage(project_id: str):
    try:
        _repo.get_project(project_id)  # 404 if missing
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Project not found")
    stage = _repo.get_current_stage(project_id)
    return _stage_to_dict(stage) if stage else None


@router.patch("/stages/{stage_id}/status")
def update_stage_status(stage_id: str, payload: StageStatusUpdate, user: CurrentUser = Depends(get_current_user)):
    try:
        new_status = StageStatus(payload.status)
    except ValueError:
        raise HTTPException(status_code=422, detail=f"Unknown status: {payload.status}")
    try:
        updated = _repo.update_stage_status(stage_id, new_status, acting_user_id=user.user_id)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Stage not found")
    except AuthorizationError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValidationError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return _stage_to_dict(updated)


# ---------------------------------------------------------------------------
# Day 15 - Construction Scheduling
# ---------------------------------------------------------------------------

@router.get("/projects/{project_id}/schedule")
def get_schedule(project_id: str):
    """Task 3/5: everything the Schedule UI needs in one call - stages
    (with computed duration), timeline, and progress/delay summary."""
    try:
        schedule = _repo.get_schedule(project_id, reference_date=_date.today())
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Project not found")

    timeline = schedule["timeline"]
    return {
        "stages": [_stage_to_dict(s) for s in schedule["stages"]],
        "timeline": {
            "planned_start": timeline["planned_start"].isoformat() if timeline["planned_start"] else None,
            "planned_end": timeline["planned_end"].isoformat() if timeline["planned_end"] else None,
            "duration_days": timeline["duration_days"],
        },
        "progress": schedule["progress"],
    }


@router.patch("/stages/{stage_id}/schedule")
def update_stage_schedule(stage_id: str, payload: StageScheduleUpdate, user: CurrentUser = Depends(get_current_user)):
    """Task 6: reschedule a stage's planned/actual dates. Returns 409
    (not 422) for scheduling-rule violations, distinct from basic
    field-validation errors, since these are business-rule conflicts
    against OTHER stages' data, not malformed input.

    BUG FIX (Day 15 audit): previously built `updates` by checking
    `if value is not None`, which made an explicit {"planned_start":
    null} (customer intent: clear this date) indistinguishable from the
    field simply not being sent - both produced None on the Pydantic
    model, silently dropping the clear request. Fixed to use
    `exclude_unset=True` (same pattern as `update_project`, above in
    this file), which distinguishes "field present with value null"
    from "field absent" before Pydantic collapses them both to None.
    """
    raw_updates = payload.model_dump(exclude_unset=True)
    updates = {
        field_name: (_date.fromisoformat(value) if value is not None else None)
        for field_name, value in raw_updates.items()
    }

    try:
        updated = _repo.update_stage_schedule(stage_id, updates, acting_user_id=user.user_id)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Stage not found")
    except AuthorizationError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ScheduleValidationError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return _stage_to_dict(updated)


def _assignment_to_dict(a) -> dict:
    return {
        "assignment_id": a.assignment_id, "project_id": a.project_id, "stage_id": a.stage_id,
        "resource_type": a.resource_type, "resource_id": a.resource_id, "resource_name": a.resource_name,
        "status": a.status.value, "conflict_warning": a.conflict_warning,
    }


@router.post("/stages/{stage_id}/assignments", status_code=201)
def create_assignment(stage_id: str, payload: AssignmentCreate, user: CurrentUser = Depends(get_current_user)):
    """Day 16: looks up the Engineer/LabourTeam via the existing
    app.resources repository (reused, not duplicated) for a name +
    availability snapshot, then delegates to ProjectRepository for the
    actual assignment + conflict checks."""
    if payload.resource_type not in ("engineer", "labour_team"):
        raise HTTPException(status_code=422, detail="resource_type must be 'engineer' or 'labour_team'")

    try:
        if payload.resource_type == "engineer":
            resource = _resource_repo.get_engineer(payload.resource_id)
            resource_name = resource.full_name
        else:
            resource = _resource_repo.get_labour_team(payload.resource_id)
            resource_name = resource.team_name
    except ResourceNotFoundError:
        raise HTTPException(status_code=404, detail=f"{payload.resource_type} not found")

    from app.resources.models import AvailabilityStatus
    is_unavailable = resource.availability.status == AvailabilityStatus.UNAVAILABLE

    try:
        created = _repo.create_assignment(
            stage_id, payload.resource_type, payload.resource_id, resource_name, is_unavailable, user.user_id
        )
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Stage not found")
    except AuthorizationError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except (AssignmentConflictError, ValidationError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return _assignment_to_dict(created)


@router.get("/stages/{stage_id}/assignments", response_model=List[dict])
def list_stage_assignments(stage_id: str):
    return [_assignment_to_dict(a) for a in _repo.list_assignments_for_stage(stage_id)]


@router.get("/projects/{project_id}/assignments", response_model=List[dict])
def list_project_assignments(project_id: str):
    try:
        _repo.get_project(project_id)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Project not found")
    return [_assignment_to_dict(a) for a in _repo.list_assignments_for_project(project_id)]


@router.delete("/assignments/{assignment_id}", status_code=204)
def remove_assignment(assignment_id: str, user: CurrentUser = Depends(get_current_user)):
    try:
        _repo.remove_assignment(assignment_id, user.user_id)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Assignment not found")
    except AuthorizationError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
