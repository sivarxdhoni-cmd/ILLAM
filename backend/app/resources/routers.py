"""
ILLAM Backend - Resource Discovery Foundation
app/resources/routers.py

FastAPI routes, matching the Day 7 API contract conventions:
    GET/POST   /api/v1/suppliers
    GET/PATCH  /api/v1/suppliers/{id}
    PATCH      /api/v1/suppliers/{id}/verification   (admin only)
    ... (same pattern for /engineers and /labour-teams)
    GET        /api/v1/materials/{category}/compare

*** NOT EXECUTED IN THIS SANDBOX - see honesty note in schemas.py ***
This module is written against the real API surface and IS the layer
you should `pip install fastapi uvicorn` and run locally to verify.
It delegates all actual logic to app/resources/repository.py and
app/resources/search.py, which ARE tested (see tests/test_resources.py
and the Day 9 report for real, executed test output).
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from .comparison import build_material_comparison, to_public_dict
from .models import (
    AvailabilityStatus,
    Engineer,
    EngineerSpecialization,
    LabourSkill,
    LabourTeam,
    Location,
    MaterialCategory,
    MaterialListing,
    RequestStatus,
    ResourceRequest,
    ResourceType,
    Supplier,
    VerificationStatus,
)
from .repository import AuthorizationError, InvalidTransitionError, NotFoundError, ResourceRepository, UnavailableResourceError
from .schemas import (
    EngineerCreate,
    LabourTeamCreate,
    MaterialComparisonRow,
    ResourceRequestCreate,
    ResourceRequestResponse,
    ResourceRequestStatusUpdate,
    SupplierCreate,
    SupplierOwnerResponse,
    SupplierResponse,
    VerificationUpdate,
)
from .search import (
    EngineerSearchParams,
    LabourTeamSearchParams,
    SupplierSearchParams,
    paginate,
    search_engineers,
    search_labour_teams,
    search_suppliers,
)

router = APIRouter(prefix="/api/v1")

# Single process-lifetime in-memory repository for this sandbox/dev
# reference implementation. Replace with a real SQLAlchemy-backed
# repository (see Day 6 schema) before deploying - the interface is
# designed to be a drop-in swap (same method signatures).
_repo = ResourceRepository()


# ---------------------------------------------------------------------------
# Auth placeholder - this is NOT the real ILLAM auth system (Day 4
# FR-AUTH-001 covers that). This stub exists only so this module is
# self-contained and testable in isolation. Replace with the real
# session/JWT-derived current-user dependency during integration.
# ---------------------------------------------------------------------------

class CurrentUser:
    def __init__(self, user_id: str, role: str):
        self.user_id = user_id
        self.role = role


def get_current_user(
    x_user_id: str = Query(..., alias="x_user_id"),
    x_user_role: str = Query("user", alias="x_user_role"),
) -> CurrentUser:
    """
    PLACEHOLDER ONLY. Real implementation must derive user_id/role from
    the validated session/JWT (Day 7 Section 30: "never trust a role
    field sent by the client"). Query-param-based identity, as used
    here, is UNSAFE for anything beyond local development testing and
    MUST be replaced before any real deployment.
    """
    return CurrentUser(user_id=x_user_id, role=x_user_role)


# ---------------------------------------------------------------------------
# Suppliers
# ---------------------------------------------------------------------------

@router.post("/suppliers", response_model=SupplierOwnerResponse, status_code=status.HTTP_201_CREATED)
def create_supplier(payload: SupplierCreate, user: CurrentUser = Depends(get_current_user)):
    supplier = Supplier(
        business_name=payload.business_name,
        contact_info=payload.contact_info,
        location=Location(**payload.location.model_dump()),
        materials=[
            MaterialListing(
                material_id=f"mat-{i}",
                category=m.category,
                product_name=m.product_name,
                unit=m.unit,
                price=m.price,
                quality_notes=m.quality_notes,
                minimum_order_quantity=m.minimum_order_quantity,
                delivery_available=m.delivery_available,
            )
            for i, m in enumerate(payload.materials)
        ],
    )
    created = _repo.create_supplier(supplier, acting_user_id=user.user_id)
    return to_public_dict(created, include_private=True)


@router.get("/suppliers/{supplier_id}", response_model=SupplierResponse)
def get_supplier(supplier_id: str, user: Optional[CurrentUser] = Depends(get_current_user)):
    try:
        supplier = _repo.get_supplier(supplier_id)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Supplier not found")

    is_owner_or_admin = user.user_id == supplier.owner_user_id or user.role == "admin"
    return to_public_dict(supplier, include_private=is_owner_or_admin)


@router.get("/suppliers")
def search_suppliers_endpoint(
    q: Optional[str] = Query(None, description="Free-text search across supplier/material name (Task 3)"),
    material_category: Optional[MaterialCategory] = None,
    max_distance_km: Optional[float] = None,
    max_price: Optional[float] = None,
    min_rating: Optional[float] = None,
    quality_verified_only: bool = Query(False, description="Day 13 Task 1: only suppliers with an evidence-backed quality claim"),
    availability: Optional[AvailabilityStatus] = None,
    delivery_available: Optional[bool] = None,
    lat: Optional[float] = None,
    lng: Optional[float] = None,
    sort_by: Optional[str] = Query(None, description="price | rating | availability (Task 9)"),
    sort_descending: bool = False,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    near_location = Location(latitude=lat, longitude=lng) if lat is not None and lng is not None else None
    params = SupplierSearchParams(
        query=q,
        material_category=material_category,
        near_location=near_location,
        max_distance_km=max_distance_km,
        max_price=max_price,
        min_rating=min_rating,
        quality_verified_only=quality_verified_only,
        require_availability=availability,
        sort_by=sort_by,
        sort_descending=sort_descending,
    )
    results = search_suppliers(_repo.list_suppliers(), params)
    if delivery_available is not None:
        results = [r for r in results if r.materials and any(
            m.delivery_available == delivery_available for m in r.materials
        )]
    page = paginate(results, limit=limit, offset=offset)
    return {
        "data": [to_public_dict(r, include_private=False) for r in page.items],
        "pagination": {"total_count": page.total_count, "limit": page.limit,
                        "offset": page.offset, "has_more": page.has_more},
    }


@router.patch("/suppliers/{supplier_id}", response_model=SupplierOwnerResponse)
def update_supplier(supplier_id: str, updates: dict, user: CurrentUser = Depends(get_current_user)):
    try:
        updated = _repo.update_supplier(supplier_id, updates, user.user_id, user.role)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Supplier not found")
    except AuthorizationError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    return to_public_dict(updated, include_private=True)


@router.patch("/suppliers/{supplier_id}/verification", response_model=SupplierOwnerResponse)
def set_supplier_verification(
    supplier_id: str, payload: VerificationUpdate, user: CurrentUser = Depends(get_current_user)
):
    try:
        updated = _repo.set_verification_status(
            "supplier", supplier_id, payload.new_status, acting_role=user.role
        )
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Supplier not found")
    except AuthorizationError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    return to_public_dict(updated, include_private=True)


# ---------------------------------------------------------------------------
# Engineers  (same pattern as Suppliers)
# ---------------------------------------------------------------------------

@router.post("/engineers", status_code=status.HTTP_201_CREATED)
def create_engineer(payload: EngineerCreate, user: CurrentUser = Depends(get_current_user)):
    engineer = Engineer(
        full_name=payload.full_name,
        contact_info=payload.contact_info,
        specialization=payload.specialization,
        experience_years=payload.experience_years,
        location=Location(**payload.location.model_dump()),
        service_radius_km=payload.service_radius_km,
        portfolio_summary=payload.portfolio_summary,
        budget_min=payload.budget_min,
        budget_max=payload.budget_max,
    )
    created = _repo.create_engineer(engineer, acting_user_id=user.user_id)
    return to_public_dict(created, include_private=True)


@router.get("/engineers/{engineer_id}")
def get_engineer(engineer_id: str, user: CurrentUser = Depends(get_current_user)):
    try:
        engineer = _repo.get_engineer(engineer_id)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Engineer not found")
    is_owner_or_admin = user.user_id == engineer.owner_user_id or user.role == "admin"
    return to_public_dict(engineer, include_private=is_owner_or_admin)


@router.get("/engineers")
def search_engineers_endpoint(
    q: Optional[str] = Query(None, description="Free-text search by engineer name (Task 3)"),
    specialization: Optional[EngineerSpecialization] = None,
    max_distance_km: Optional[float] = None,
    min_experience_years: Optional[float] = None,
    min_rating: Optional[float] = None,
    max_budget: Optional[float] = None,
    availability: Optional[AvailabilityStatus] = None,
    lat: Optional[float] = None,
    lng: Optional[float] = None,
    sort_by: Optional[str] = Query(None, description="rating | experience | budget | availability (Task 9)"),
    sort_descending: bool = True,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    near_location = Location(latitude=lat, longitude=lng) if lat is not None and lng is not None else None
    params = EngineerSearchParams(
        query=q,
        specialization=specialization,
        near_location=near_location,
        max_distance_km=max_distance_km,
        min_experience_years=min_experience_years,
        min_rating=min_rating,
        max_budget=max_budget,
        require_availability=availability,
        sort_by=sort_by,
        sort_descending=sort_descending,
    )
    results = search_engineers(_repo.list_engineers(), params)
    page = paginate(results, limit=limit, offset=offset)
    return {
        "data": [to_public_dict(r, include_private=False) for r in page.items],
        "pagination": {"total_count": page.total_count, "limit": page.limit,
                        "offset": page.offset, "has_more": page.has_more},
    }


@router.patch("/engineers/{engineer_id}/verification")
def set_engineer_verification(
    engineer_id: str, payload: VerificationUpdate, user: CurrentUser = Depends(get_current_user)
):
    try:
        updated = _repo.set_verification_status(
            "engineer", engineer_id, payload.new_status, acting_role=user.role
        )
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Engineer not found")
    except AuthorizationError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    return to_public_dict(updated, include_private=True)


# ---------------------------------------------------------------------------
# Labour Teams  (same pattern again)
# ---------------------------------------------------------------------------

@router.post("/labour-teams", status_code=status.HTTP_201_CREATED)
def create_labour_team(payload: LabourTeamCreate, user: CurrentUser = Depends(get_current_user)):
    team = LabourTeam(
        labour_head_name=payload.labour_head_name,
        contact_info=payload.contact_info,
        team_name=payload.team_name,
        skills=payload.skills,
        team_size=payload.team_size,
        location=Location(**payload.location.model_dump()),
        service_radius_km=payload.service_radius_km,
        experience_years=payload.experience_years,
        budget_min=payload.budget_min,
        budget_max=payload.budget_max,
    )
    created = _repo.create_labour_team(team, acting_user_id=user.user_id)
    return to_public_dict(created, include_private=True)


@router.get("/labour-teams/{team_id}")
def get_labour_team(team_id: str, user: CurrentUser = Depends(get_current_user)):
    try:
        team = _repo.get_labour_team(team_id)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Labour team not found")
    is_owner_or_admin = user.user_id == team.owner_user_id or user.role == "admin"
    return to_public_dict(team, include_private=is_owner_or_admin)


@router.get("/labour-teams")
def search_labour_teams_endpoint(
    q: Optional[str] = Query(None, description="Free-text search by team/Labour Head name (Task 3)"),
    skill: Optional[LabourSkill] = None,
    max_distance_km: Optional[float] = None,
    min_team_size: Optional[int] = None,
    min_experience_years: Optional[float] = None,
    min_rating: Optional[float] = None,
    max_budget: Optional[float] = None,
    availability: Optional[AvailabilityStatus] = None,
    lat: Optional[float] = None,
    lng: Optional[float] = None,
    sort_by: Optional[str] = Query(None, description="rating | experience | team_size | budget | availability"),
    sort_descending: bool = True,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    near_location = Location(latitude=lat, longitude=lng) if lat is not None and lng is not None else None
    params = LabourTeamSearchParams(
        query=q,
        skill=skill,
        near_location=near_location,
        max_distance_km=max_distance_km,
        min_team_size=min_team_size,
        min_experience_years=min_experience_years,
        min_rating=min_rating,
        max_budget=max_budget,
        require_availability=availability,
        sort_by=sort_by,
        sort_descending=sort_descending,
    )
    results = search_labour_teams(_repo.list_labour_teams(), params)
    page = paginate(results, limit=limit, offset=offset)
    return {
        "data": [to_public_dict(r, include_private=False) for r in page.items],
        "pagination": {"total_count": page.total_count, "limit": page.limit,
                        "offset": page.offset, "has_more": page.has_more},
    }


@router.patch("/labour-teams/{team_id}/verification")
def set_labour_team_verification(
    team_id: str, payload: VerificationUpdate, user: CurrentUser = Depends(get_current_user)
):
    try:
        updated = _repo.set_verification_status(
            "labour_team", team_id, payload.new_status, acting_role=user.role
        )
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Labour team not found")
    except AuthorizationError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    return to_public_dict(updated, include_private=True)


# ---------------------------------------------------------------------------
# Material Comparison (Task 10)
# ---------------------------------------------------------------------------

@router.get("/materials/{category}/compare", response_model=List[MaterialComparisonRow])
def compare_material(category: MaterialCategory):
    return build_material_comparison(_repo.list_suppliers(), category)


# ---------------------------------------------------------------------------
# Day 11 - Resource Requests (Task 5)
# ---------------------------------------------------------------------------

def _request_to_dict(req: ResourceRequest) -> dict:
    return {
        "request_id": req.request_id, "project_id": req.project_id, "stage": req.stage,
        "resource_type": req.resource_type.value, "resource_id": req.resource_id,
        "requested_by": req.requested_by,
        "required_from": req.required_from.isoformat() if req.required_from else None,
        "required_until": req.required_until.isoformat() if req.required_until else None,
        "budget": req.budget, "notes": req.notes, "status": req.status.value,
        "created_at": req.created_at.isoformat(), "updated_at": req.updated_at.isoformat(),
    }


@router.post("/requests", response_model=ResourceRequestResponse, status_code=201)
def create_request(payload: ResourceRequestCreate, user: CurrentUser = Depends(get_current_user)):
    from datetime import datetime as _dt

    try:
        resource_type = ResourceType(payload.resource_type)
    except ValueError:
        raise HTTPException(status_code=422, detail=f"Unknown resource_type: {payload.resource_type}")

    req = ResourceRequest(
        project_id=payload.project_id, stage=payload.stage, resource_type=resource_type,
        resource_id=payload.resource_id, budget=payload.budget, notes=payload.notes,
        required_from=_dt.fromisoformat(payload.required_from) if payload.required_from else None,
        required_until=_dt.fromisoformat(payload.required_until) if payload.required_until else None,
    )
    try:
        created = _repo.create_request(req, acting_user_id=user.user_id)
    except NotFoundError:
        raise HTTPException(status_code=404, detail=f"{payload.resource_type} {payload.resource_id} not found")
    except UnavailableResourceError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return _request_to_dict(created)


@router.get("/requests/{request_id}", response_model=ResourceRequestResponse)
def get_request(request_id: str, user: CurrentUser = Depends(get_current_user)):
    try:
        req = _repo.get_request(request_id)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Request not found")
    return _request_to_dict(req)


@router.get("/requests", response_model=List[ResourceRequestResponse])
def list_requests(
    project_id: Optional[str] = Query(None),
    as_resource_owner: bool = Query(False, description="If true, list requests directed at MY resources"),
    user: CurrentUser = Depends(get_current_user),
):
    if project_id:
        results = _repo.list_requests_for_project(project_id)
    elif as_resource_owner:
        results = _repo.list_requests_for_resource_owner(user.user_id)
    else:
        raise HTTPException(status_code=422, detail="Provide project_id or as_resource_owner=true")
    return [_request_to_dict(r) for r in results]


@router.patch("/requests/{request_id}/status", response_model=ResourceRequestResponse)
def update_request_status(
    request_id: str, payload: ResourceRequestStatusUpdate, user: CurrentUser = Depends(get_current_user)
):
    try:
        new_status = RequestStatus(payload.status)
    except ValueError:
        raise HTTPException(status_code=422, detail=f"Unknown status: {payload.status}")

    try:
        updated = _repo.update_request_status(
            request_id, new_status, acting_user_id=user.user_id, acting_role=user.role
        )
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Request not found")
    except InvalidTransitionError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except AuthorizationError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    return _request_to_dict(updated)
