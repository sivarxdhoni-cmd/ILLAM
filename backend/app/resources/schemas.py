"""
ILLAM Backend - Resource Discovery Foundation
app/resources/schemas.py

Pydantic request/response schemas, following the Day 7 API contract
conventions exactly (field names match Day 6 entities).

*** NOT EXECUTED IN THIS SANDBOX ***
This file requires `pydantic` (and, via schemas.py -> routers.py,
`fastapi`), neither of which could be installed here (no network
access - see the Day 9 report). It is written to be immediately usable
once you `pip install -r requirements.txt` on your machine - see
backend/requirements.txt and backend/README.md for exact steps.
"""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field

from .models import (
    AvailabilityStatus,
    EngineerSpecialization,
    LabourSkill,
    MaterialCategory,
    VerificationStatus,
)


class LocationSchema(BaseModel):
    latitude: float
    longitude: float
    address_text: str = ""
    city: str = ""
    district: str = ""
    state: str = ""
    country: str = ""


class MaterialListingCreate(BaseModel):
    category: MaterialCategory
    product_name: str
    unit: str
    price: Optional[float] = None
    quality_notes: str = ""
    minimum_order_quantity: Optional[float] = None
    delivery_available: bool = False


class MaterialListingResponse(MaterialListingCreate):
    material_id: str
    availability_status: AvailabilityStatus
    quality_evidence_source: Optional[str] = None
    updated_at: datetime


class SupplierCreate(BaseModel):
    business_name: str
    contact_info: str
    location: LocationSchema
    materials: List[MaterialListingCreate] = Field(default_factory=list)


class SupplierUpdate(BaseModel):
    business_name: Optional[str] = None
    location: Optional[LocationSchema] = None
    # NOTE: verification_status intentionally NOT present here - it must
    # only be settable via the dedicated admin verification endpoint
    # (see routers.py: PATCH /suppliers/{id}/verification).


class SupplierResponse(BaseModel):
    supplier_id: str
    business_name: str
    location: LocationSchema
    materials: List[MaterialListingResponse]
    rating: Optional[float]
    review_count: int
    verification_status: VerificationStatus
    created_at: datetime
    updated_at: datetime
    # contact_info deliberately omitted from the default public response
    # model - see SupplierOwnerResponse for the owner/admin-only variant.


class SupplierOwnerResponse(SupplierResponse):
    contact_info: str


class EngineerCreate(BaseModel):
    full_name: str
    contact_info: str
    specialization: EngineerSpecialization
    experience_years: float = 0.0
    location: LocationSchema
    service_radius_km: float = 25.0
    portfolio_summary: str = ""
    budget_min: Optional[float] = None
    budget_max: Optional[float] = None


class EngineerResponse(BaseModel):
    engineer_id: str
    full_name: str
    specialization: EngineerSpecialization
    experience_years: float
    location: LocationSchema
    service_radius_km: float
    portfolio_summary: str
    budget_min: Optional[float]
    budget_max: Optional[float]
    rating: Optional[float]
    review_count: int
    verification_status: VerificationStatus
    availability_status: AvailabilityStatus
    current_project_ref: Optional[str]
    expected_completion: Optional[datetime]
    next_available_date: Optional[datetime]
    created_at: datetime
    updated_at: datetime


class LabourTeamCreate(BaseModel):
    labour_head_name: str
    contact_info: str
    team_name: str
    skills: List[LabourSkill]
    team_size: int
    location: LocationSchema
    service_radius_km: float = 25.0
    experience_years: float = 0.0
    budget_min: Optional[float] = None
    budget_max: Optional[float] = None


class LabourTeamResponse(BaseModel):
    team_id: str
    labour_head_name: str
    team_name: str
    skills: List[LabourSkill]
    team_size: int
    location: LocationSchema
    service_radius_km: float
    experience_years: float
    budget_min: Optional[float]
    budget_max: Optional[float]
    rating: Optional[float]
    review_count: int
    verification_status: VerificationStatus
    availability_status: AvailabilityStatus
    current_project_ref: Optional[str]
    expected_completion: Optional[datetime]
    next_available_date: Optional[datetime]
    created_at: datetime
    updated_at: datetime


class VerificationUpdate(BaseModel):
    """Body for the admin-only verification endpoint."""
    new_status: VerificationStatus


class MaterialComparisonRow(BaseModel):
    supplier_id: str
    supplier_name: str
    material: str
    unit: str
    price: Optional[float]
    price_data_source: str
    quality_notes: str
    quality_verified: bool
    availability: str
    delivery_available: bool
    rating: Optional[float]
    rating_review_count: int
    is_demo_data: bool


# ---------------------------------------------------------------------------
# Day 11 - Resource Requests
# ---------------------------------------------------------------------------

class ResourceRequestCreate(BaseModel):
    project_id: str
    stage: str
    resource_type: str  # "engineer" | "labour_team" | "supplier"
    resource_id: str
    required_from: Optional[str] = None  # ISO datetime
    required_until: Optional[str] = None
    budget: Optional[float] = None
    notes: str = ""
    # No `status` field here - status is never client-settable at creation.


class ResourceRequestStatusUpdate(BaseModel):
    status: str  # "Accepted" | "Rejected" | "Completed"


class ResourceRequestResponse(BaseModel):
    request_id: str
    project_id: str
    stage: str
    resource_type: str
    resource_id: str
    requested_by: str
    required_from: Optional[str]
    required_until: Optional[str]
    budget: Optional[float]
    notes: str
    status: str
    created_at: str
    updated_at: str
