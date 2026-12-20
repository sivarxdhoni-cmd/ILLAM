"""
ILLAM Backend - Resource Discovery Router
backend/app/resources/routers.py

Integrated with secure bearer-token authentication (app.auth.deps),
persistent SQLite storage (app.persistence), audit logs, and
notifications. Public search/profile browsing works without auth
(private fields stripped server-side); mutations and private views
require a valid authenticated session.
"""

from datetime import datetime as _dt
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth.deps import CurrentUser, get_current_user, get_optional_user
from app.db import create_notification, log_audit
from app.persistence import save_engineer, save_labour_team, save_request, save_supplier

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
)
from .repository import (
    AuthorizationError,
    InvalidTransitionError,
    NotFoundError,
    ResourceRepository,
    UnavailableResourceError,
)
from .schemas import (
    EngineerCreate,
    LabourTeamCreate,
    MaterialComparisonRow,
    ResourceRequestCreate,
    ResourceRequestResponse,
    ResourceRequestStatusUpdate,
    SupplierCreate,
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

router = APIRouter(prefix="/api/v1", tags=["resources"])
_repo = ResourceRepository()


# ---------------------------------------------------------------------------
# Suppliers
# ---------------------------------------------------------------------------

@router.post("/suppliers", status_code=status.HTTP_201_CREATED)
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
    save_supplier(created)
    log_audit(user.user_id, "supplier.create", "supplier", created.supplier_id)
    return to_public_dict(created, include_private=True)


@router.get("/suppliers/{supplier_id}")
def get_supplier(supplier_id: str, user: Optional[CurrentUser] = Depends(get_optional_user)):
    try:
        supplier = _repo.get_supplier(supplier_id)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Supplier not found")

    is_owner_or_admin = bool(
        user and (user.user_id == supplier.owner_user_id or user.role == "admin")
    )
    return to_public_dict(supplier, include_private=is_owner_or_admin)


@router.get("/suppliers")
def search_suppliers_endpoint(
    q: Optional[str] = Query(None, description="Free-text search across supplier/material name"),
    material_category: Optional[MaterialCategory] = None,
    max_distance_km: Optional[float] = None,
    max_price: Optional[float] = None,
    min_rating: Optional[float] = None,
    quality_verified_only: bool = Query(False),
    availability: Optional[AvailabilityStatus] = None,
    delivery_available: Optional[bool] = None,
    include_unverified: bool = Query(False),
    lat: Optional[float] = None,
    lng: Optional[float] = None,
    sort_by: Optional[str] = Query(None),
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
        verified_only=not include_unverified,
        sort_by=sort_by,
        sort_descending=sort_descending,
    )
    results = search_suppliers(_repo.list_suppliers(), params)
    if delivery_available is not None:
        results = [
            r for r in results if r.materials and any(m.delivery_available == delivery_available for m in r.materials)
        ]
    page = paginate(results, limit=limit, offset=offset)
    return {
        "data": [to_public_dict(r, include_private=False) for r in page.items],
        "pagination": {
            "total_count": page.total_count,
            "limit": page.limit,
            "offset": page.offset,
            "has_more": page.has_more,
        },
    }


@router.patch("/suppliers/{supplier_id}")
def update_supplier(supplier_id: str, updates: dict, user: CurrentUser = Depends(get_current_user)):
    try:
        updated = _repo.update_supplier(supplier_id, updates, user.user_id, user.role)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Supplier not found")
    except AuthorizationError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    save_supplier(updated)
    return to_public_dict(updated, include_private=True)


@router.patch("/suppliers/{supplier_id}/verification")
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
    save_supplier(updated)
    log_audit(user.user_id, "supplier.verify", "supplier", supplier_id, {"status": payload.new_status.value})
    create_notification(
        updated.owner_user_id,
        "Verification Status Updated",
        f"Your supplier profile '{updated.business_name}' is now: {payload.new_status.value}.",
    )
    return to_public_dict(updated, include_private=True)


# ---------------------------------------------------------------------------
# Engineers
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
    save_engineer(created)
    log_audit(user.user_id, "engineer.create", "engineer", created.engineer_id)
    return to_public_dict(created, include_private=True)


@router.get("/engineers/{engineer_id}")
def get_engineer(engineer_id: str, user: Optional[CurrentUser] = Depends(get_optional_user)):
    try:
        engineer = _repo.get_engineer(engineer_id)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Engineer not found")
    is_owner_or_admin = bool(
        user and (user.user_id == engineer.owner_user_id or user.role == "admin")
    )
    return to_public_dict(engineer, include_private=is_owner_or_admin)


@router.get("/engineers")
def search_engineers_endpoint(
    q: Optional[str] = Query(None),
    specialization: Optional[EngineerSpecialization] = None,
    max_distance_km: Optional[float] = None,
    min_experience_years: Optional[float] = None,
    min_rating: Optional[float] = None,
    max_budget: Optional[float] = None,
    availability: Optional[AvailabilityStatus] = None,
    include_unverified: bool = Query(False),
    lat: Optional[float] = None,
    lng: Optional[float] = None,
    sort_by: Optional[str] = Query(None),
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
        verified_only=not include_unverified,
        sort_by=sort_by,
        sort_descending=sort_descending,
    )
    results = search_engineers(_repo.list_engineers(), params)
    page = paginate(results, limit=limit, offset=offset)
    return {
        "data": [to_public_dict(r, include_private=False) for r in page.items],
        "pagination": {
            "total_count": page.total_count,
            "limit": page.limit,
            "offset": page.offset,
            "has_more": page.has_more,
        },
    }


@router.patch("/engineers/{engineer_id}")
def update_engineer(engineer_id: str, updates: dict, user: CurrentUser = Depends(get_current_user)):
    try:
        updated = _repo.update_engineer(engineer_id, updates, user.user_id, user.role)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Engineer not found")
    except AuthorizationError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    save_engineer(updated)
    return to_public_dict(updated, include_private=True)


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
    save_engineer(updated)
    log_audit(user.user_id, "engineer.verify", "engineer", engineer_id, {"status": payload.new_status.value})
    create_notification(
        updated.owner_user_id,
        "Verification Status Updated",
        f"Your engineer profile '{updated.full_name}' is now: {payload.new_status.value}.",
    )
    return to_public_dict(updated, include_private=True)


# ---------------------------------------------------------------------------
# Labour Teams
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
    save_labour_team(created)
    log_audit(user.user_id, "labour_team.create", "labour_team", created.team_id)
    return to_public_dict(created, include_private=True)


@router.get("/labour-teams/{team_id}")
def get_labour_team(team_id: str, user: Optional[CurrentUser] = Depends(get_optional_user)):
    try:
        team = _repo.get_labour_team(team_id)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Labour team not found")
    is_owner_or_admin = bool(
        user and (user.user_id == team.owner_user_id or user.role == "admin")
    )
    return to_public_dict(team, include_private=is_owner_or_admin)


@router.get("/labour-teams")
def search_labour_teams_endpoint(
    q: Optional[str] = Query(None),
    skill: Optional[LabourSkill] = None,
    max_distance_km: Optional[float] = None,
    min_team_size: Optional[int] = None,
    min_experience_years: Optional[float] = None,
    min_rating: Optional[float] = None,
    max_budget: Optional[float] = None,
    availability: Optional[AvailabilityStatus] = None,
    include_unverified: bool = Query(False),
    lat: Optional[float] = None,
    lng: Optional[float] = None,
    sort_by: Optional[str] = Query(None),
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
        verified_only=not include_unverified,
        sort_by=sort_by,
        sort_descending=sort_descending,
    )
    results = search_labour_teams(_repo.list_labour_teams(), params)
    page = paginate(results, limit=limit, offset=offset)
    return {
        "data": [to_public_dict(r, include_private=False) for r in page.items],
        "pagination": {
            "total_count": page.total_count,
            "limit": page.limit,
            "offset": page.offset,
            "has_more": page.has_more,
        },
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
    save_labour_team(updated)
    log_audit(user.user_id, "labour_team.verify", "labour_team", team_id, {"status": payload.new_status.value})
    create_notification(
        updated.owner_user_id,
        "Verification Status Updated",
        f"Your labour team '{updated.team_name}' is now: {payload.new_status.value}.",
    )
    return to_public_dict(updated, include_private=True)


# ---------------------------------------------------------------------------
# Owner "My Listings" endpoint for role dashboards
# ---------------------------------------------------------------------------

@router.get("/my-listings")
def get_my_listings(user: CurrentUser = Depends(get_current_user)):
    return {
        "suppliers": [to_public_dict(s, include_private=True) for s in _repo.list_suppliers() if s.owner_user_id == user.user_id],
        "engineers": [to_public_dict(e, include_private=True) for e in _repo.list_engineers() if e.owner_user_id == user.user_id],
        "labour_teams": [to_public_dict(t, include_private=True) for t in _repo.list_labour_teams() if t.owner_user_id == user.user_id],
    }


# ---------------------------------------------------------------------------
# Material Comparison
# ---------------------------------------------------------------------------

@router.get("/materials/{category}/compare", response_model=List[MaterialComparisonRow])
def compare_material(category: MaterialCategory):
    return build_material_comparison(_repo.list_suppliers(), category)


# ---------------------------------------------------------------------------
# Resource Requests / Bookings
# ---------------------------------------------------------------------------

def _request_to_dict(req: ResourceRequest) -> dict:
    return {
        "request_id": req.request_id,
        "project_id": req.project_id,
        "stage": req.stage,
        "resource_type": req.resource_type.value,
        "resource_id": req.resource_id,
        "requested_by": req.requested_by,
        "required_from": req.required_from.isoformat() if req.required_from else None,
        "required_until": req.required_until.isoformat() if req.required_until else None,
        "budget": req.budget,
        "notes": req.notes,
        "status": req.status.value,
        "created_at": req.created_at.isoformat(),
        "updated_at": req.updated_at.isoformat(),
    }


@router.post("/requests", response_model=ResourceRequestResponse, status_code=201)
def create_request(payload: ResourceRequestCreate, user: CurrentUser = Depends(get_current_user)):
    try:
        resource_type = ResourceType(payload.resource_type)
    except ValueError:
        raise HTTPException(status_code=422, detail=f"Unknown resource_type: {payload.resource_type}")

    req_from = _dt.fromisoformat(payload.required_from) if payload.required_from else None
    req_until = _dt.fromisoformat(payload.required_until) if payload.required_until else None

    # Prevent overlapping confirmed bookings for the same engineer/labour team
    if resource_type in (ResourceType.ENGINEER, ResourceType.LABOUR_TEAM) and req_from and req_until:
        for existing in _repo._requests.values():
            if (
                existing.resource_type == resource_type
                and existing.resource_id == payload.resource_id
                and existing.status == RequestStatus.ACCEPTED
                and existing.required_from
                and existing.required_until
            ):
                if req_from <= existing.required_until and existing.required_from <= req_until:
                    raise HTTPException(
                        status_code=409,
                        detail="This resource already has a confirmed booking overlapping those dates.",
                    )

    req = ResourceRequest(
        project_id=payload.project_id,
        stage=payload.stage,
        resource_type=resource_type,
        resource_id=payload.resource_id,
        budget=payload.budget,
        notes=payload.notes,
        required_from=req_from,
        required_until=req_until,
    )
    try:
        created = _repo.create_request(req, acting_user_id=user.user_id)
    except NotFoundError:
        raise HTTPException(status_code=404, detail=f"{payload.resource_type} {payload.resource_id} not found")
    except UnavailableResourceError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    save_request(created)
    try:
        resource = _repo._get_resource_getter(resource_type)(payload.resource_id)
        create_notification(
            resource.owner_user_id,
            "New Booking Request",
            f"You received a booking request for stage '{payload.stage}'.",
        )
    except NotFoundError:
        pass
    log_audit(user.user_id, "request.create", "resource_request", created.request_id, {"resource_id": payload.resource_id})
    return _request_to_dict(created)


@router.get("/requests/{request_id}", response_model=ResourceRequestResponse)
def get_request(request_id: str, user: CurrentUser = Depends(get_current_user)):
    try:
        req = _repo.get_request(request_id)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Request not found")
    is_requester = req.requested_by == user.user_id
    is_owner = False
    try:
        resource = _repo._get_resource_getter(req.resource_type)(req.resource_id)
        is_owner = resource.owner_user_id == user.user_id
    except NotFoundError:
        pass
    if user.role != "admin" and not (is_requester or is_owner):
        raise HTTPException(status_code=403, detail="You do not have access to this request.")
    return _request_to_dict(req)


@router.get("/requests", response_model=List[ResourceRequestResponse])
def list_requests(
    project_id: Optional[str] = Query(None),
    as_resource_owner: bool = Query(False),
    user: CurrentUser = Depends(get_current_user),
):
    if project_id:
        results = [r for r in _repo.list_requests_for_project(project_id) if user.role == "admin" or r.requested_by == user.user_id]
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
    save_request(updated)
    create_notification(
        updated.requested_by,
        f"Booking Request {new_status.value}",
        f"Your request for stage '{updated.stage}' is now {new_status.value}.",
    )
    log_audit(user.user_id, "request.status", "resource_request", request_id, {"status": new_status.value})
    return _request_to_dict(updated)
