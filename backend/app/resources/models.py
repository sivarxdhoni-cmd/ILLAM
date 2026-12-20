"""
ILLAM Backend - Resource Discovery Foundation
app/resources/models.py

Domain models for Material Suppliers, Engineers, and Labour/Workforce
Teams, per Day 9's task brief and consistent with the entities already
specified in Day 6 (Database Design) - `suppliers`, `supplier_materials`,
`engineer_profiles`, `labour_teams`, etc.

IMPORTANT (honesty note): this module is written in pure Python
(dataclasses + enums only, no SQLAlchemy) specifically so it is
independently testable in an environment with no package-install
access. It is designed to map cleanly onto the Day 6 SQLAlchemy schema
later - see backend/app/resources/orm_models.py for the (untested,
not-installed-here) SQLAlchemy version that mirrors this 1:1.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional


def new_id() -> str:
    return str(uuid.uuid4())


def now() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# Task 3 - Resource categorization enums
# ---------------------------------------------------------------------------

class MaterialCategory(str, Enum):
    CEMENT = "Cement"
    STEEL = "Steel"
    BRICKS = "Bricks"
    BLOCKS = "Blocks"
    SAND = "Sand"
    AGGREGATES = "Aggregates"
    TILES = "Tiles"
    PLUMBING_MATERIALS = "Plumbing materials"
    ELECTRICAL_MATERIALS = "Electrical materials"
    PAINT = "Paint"
    ROOFING_MATERIALS = "Roofing materials"
    DOORS_AND_WINDOWS = "Doors and windows"
    OTHER = "Other"


class EngineerSpecialization(str, Enum):
    CIVIL_ENGINEER = "Civil Engineer"
    STRUCTURAL_ENGINEER = "Structural Engineer"
    ARCHITECT = "Architect"
    ELECTRICAL_ENGINEER = "Electrical Engineer"
    PLUMBING_ENGINEER = "Plumbing Engineer"
    SITE_ENGINEER = "Site Engineer"
    OTHER = "Other"


class LabourSkill(str, Enum):
    MASON = "Mason"
    CARPENTER = "Carpenter"
    ELECTRICIAN = "Electrician"
    PLUMBER = "Plumber"
    PAINTER = "Painter"
    STEEL_WORKER = "Steel worker"
    TILE_WORKER = "Tile worker"
    GENERAL_LABOUR = "General labour"
    OTHER = "Other"


class VerificationStatus(str, Enum):
    """
    Task 8 - Verification states.

    IMPORTANT: this status can ONLY be changed via
    ResourceRepository.set_verification_status(), which enforces that the
    acting user is an admin. It must never be settable through the normal
    create/update path (see Task 8: "Do not falsely mark professionals as
    verified").
    """
    PENDING_VERIFICATION = "Pending verification"
    VERIFIED = "Verified"
    REJECTED = "Rejected"
    VERIFICATION_EXPIRED = "Verification expired"


class AvailabilityStatus(str, Enum):
    """Mirrors the 4-state model from Day 6/7/8 (Engineer & Labour
    availability): AVAILABLE / PARTIALLY_AVAILABLE / BOOKED / UNAVAILABLE."""
    AVAILABLE = "Available"
    PARTIALLY_AVAILABLE = "Partially available"
    BOOKED = "Booked"
    UNAVAILABLE = "Unavailable"


# ---------------------------------------------------------------------------
# Shared value objects
# ---------------------------------------------------------------------------

@dataclass
class Location:
    """
    Task 26 privacy note (Day 6): store precise coordinates internally,
    but expose only an approximate location (city/district + radius) in
    public-facing search results. `is_approximate` marks which case a
    given Location instance represents.
    """
    latitude: float
    longitude: float
    address_text: str = ""
    city: str = ""
    district: str = ""
    state: str = ""
    country: str = ""
    is_approximate: bool = True

    def distance_km_to(self, other: "Location") -> float:
        """Haversine distance in kilometers (stdlib math only)."""
        import math

        r = 6371.0  # Earth radius, km
        lat1, lon1 = math.radians(self.latitude), math.radians(self.longitude)
        lat2, lon2 = math.radians(other.latitude), math.radians(other.longitude)
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = (
            math.sin(dlat / 2) ** 2
            + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
        )
        c = 2 * math.asin(min(1.0, math.sqrt(a)))
        return r * c


@dataclass
class AvailabilityRecord:
    """
    Task 9 - Availability foundation.

    `is_demo_data` MUST be set True for any sample/seed data used during
    development, per instruction ("Use clearly marked sample/demo data
    only where necessary for development. Do not create fake real-world
    availability.") - the API layer refuses to render availability data
    to end users unless either `is_demo_data` is explicitly acknowledged
    by the caller (dev/staging contexts) or the record came from a real
    write.
    """
    status: AvailabilityStatus
    current_project_ref: Optional[str] = None
    expected_completion: Optional[datetime] = None
    next_available_date: Optional[datetime] = None
    notes: str = ""
    is_demo_data: bool = False
    updated_at: datetime = field(default_factory=now)


# ---------------------------------------------------------------------------
# Task 2 - Resource entities
# ---------------------------------------------------------------------------

@dataclass
class MaterialListing:
    """One material a supplier offers - supports Task 10 comparison."""
    material_id: str
    category: MaterialCategory
    product_name: str
    unit: str
    price: Optional[float] = None
    quality_notes: str = ""
    quality_evidence_source: Optional[str] = None  # Day 6 Sec 13: no bare
    # "best quality" claim without an evidence source on record.
    availability_status: AvailabilityStatus = AvailabilityStatus.UNAVAILABLE
    minimum_order_quantity: Optional[float] = None
    delivery_available: bool = False
    updated_at: datetime = field(default_factory=now)
    is_demo_data: bool = False


@dataclass
class Supplier:
    supplier_id: str = field(default_factory=new_id)
    owner_user_id: str = ""  # the platform account that owns/manages this listing
    business_name: str = ""
    contact_info: str = ""  # PRIVATE - filtered out of public search results
    location: Optional[Location] = None
    materials: list = field(default_factory=list)  # list[MaterialListing]
    rating: Optional[float] = None
    review_count: int = 0
    verification_status: VerificationStatus = VerificationStatus.PENDING_VERIFICATION
    created_at: datetime = field(default_factory=now)
    updated_at: datetime = field(default_factory=now)

    def material_categories(self) -> set:
        return {m.category for m in self.materials}


@dataclass
class Engineer:
    engineer_id: str = field(default_factory=new_id)
    owner_user_id: str = ""
    full_name: str = ""
    contact_info: str = ""  # PRIVATE
    specialization: EngineerSpecialization = EngineerSpecialization.OTHER
    experience_years: float = 0.0
    location: Optional[Location] = None
    service_radius_km: float = 25.0
    portfolio_summary: str = ""
    budget_min: Optional[float] = None
    budget_max: Optional[float] = None
    rating: Optional[float] = None
    review_count: int = 0
    verification_status: VerificationStatus = VerificationStatus.PENDING_VERIFICATION
    availability: AvailabilityRecord = field(
        default_factory=lambda: AvailabilityRecord(status=AvailabilityStatus.UNAVAILABLE)
    )
    created_at: datetime = field(default_factory=now)
    updated_at: datetime = field(default_factory=now)


@dataclass
class LabourTeam:
    team_id: str = field(default_factory=new_id)
    owner_user_id: str = ""  # the Labour Head's account
    labour_head_name: str = ""
    contact_info: str = ""  # PRIVATE
    team_name: str = ""
    skills: list = field(default_factory=list)  # list[LabourSkill]
    team_size: int = 0
    location: Optional[Location] = None
    service_radius_km: float = 25.0
    experience_years: float = 0.0
    budget_min: Optional[float] = None
    budget_max: Optional[float] = None
    rating: Optional[float] = None
    review_count: int = 0
    verification_status: VerificationStatus = VerificationStatus.PENDING_VERIFICATION
    availability: AvailabilityRecord = field(
        default_factory=lambda: AvailabilityRecord(status=AvailabilityStatus.UNAVAILABLE)
    )
    created_at: datetime = field(default_factory=now)
    updated_at: datetime = field(default_factory=now)


# ---------------------------------------------------------------------------
# Day 11 - Resource Requests
# ---------------------------------------------------------------------------

class ResourceType(str, Enum):
    ENGINEER = "engineer"
    LABOUR_TEAM = "labour_team"
    SUPPLIER = "supplier"


class RequestStatus(str, Enum):
    PENDING = "Pending"
    ACCEPTED = "Accepted"
    REJECTED = "Rejected"
    COMPLETED = "Completed"


# Valid transitions (Task 4). Enforced in repository.update_request_status;
# this is the single reference map both the repo and tests use.
VALID_REQUEST_TRANSITIONS = {
    RequestStatus.PENDING: {RequestStatus.ACCEPTED, RequestStatus.REJECTED},
    RequestStatus.ACCEPTED: {RequestStatus.COMPLETED},
    RequestStatus.REJECTED: set(),
    RequestStatus.COMPLETED: set(),
}


@dataclass
class ResourceRequest:
    request_id: str = field(default_factory=new_id)
    project_id: str = ""
    stage: str = ""
    resource_type: ResourceType = ResourceType.ENGINEER
    resource_id: str = ""
    requested_by: str = ""  # client/user_id who created the request
    required_from: Optional[datetime] = None
    required_until: Optional[datetime] = None
    budget: Optional[float] = None
    notes: str = ""
    status: RequestStatus = RequestStatus.PENDING
    created_at: datetime = field(default_factory=now)
    updated_at: datetime = field(default_factory=now)
