"""
ILLAM Backend - Customer Project & Construction Stages
backend/app/projects/models.py

Day 14. Pure Python dataclasses (no SQLAlchemy), matching
app/resources/models.py's convention exactly, for the same reason:
independently testable with no package-install access in this
environment. Maps cleanly onto a future SQLAlchemy/Postgres schema.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from enum import Enum
from typing import List, Optional


def new_id() -> str:
    return str(uuid.uuid4())


def now() -> datetime:
    return datetime.now(timezone.utc)


class ProjectType(str, Enum):
    NEW_CONSTRUCTION = "New Construction"
    RENOVATION = "Renovation"
    EXTENSION = "Extension"
    INTERIOR_ONLY = "Interior Only"
    OTHER = "Other"


class ProjectStatus(str, Enum):
    PLANNING = "Planning"
    IN_PROGRESS = "In Progress"
    ON_HOLD = "On Hold"
    COMPLETED = "Completed"


class StageStatus(str, Enum):
    NOT_STARTED = "Not Started"
    IN_PROGRESS = "In Progress"
    COMPLETE = "Complete"
    DELAYED = "Delayed"


# Data-driven stage template (Task 3: "must be data-driven, not hardcoded
# only in UI"). This is the single source of truth for default stages;
# the frontend renders whatever the backend returns, it does not hardcode
# this list itself.
DEFAULT_STAGE_TEMPLATE = [
    "Planning / Approvals",
    "Site Preparation",
    "Foundation",
    "Structural Work",
    "Masonry",
    "Electrical / Plumbing",
    "Plastering",
    "Flooring",
    "Painting",
    "Final Inspection / Handover",
]


@dataclass
class Dimensions:
    """Normalized shape ready to feed a future 3D visualization pipeline
    (Task 4) - structured, not free text, but this is planning data only.
    It is NEVER treated as an approved structural/architectural drawing.
    """
    plot_length_ft: Optional[float] = None
    plot_width_ft: Optional[float] = None
    built_up_length_ft: Optional[float] = None
    built_up_width_ft: Optional[float] = None
    floors: int = 1


@dataclass
class ConstructionStage:
    stage_id: str = field(default_factory=new_id)
    project_id: str = ""
    name: str = ""
    sequence_order: int = 0
    status: StageStatus = StageStatus.NOT_STARTED
    planned_start: Optional[date] = None
    planned_end: Optional[date] = None
    actual_start: Optional[date] = None  # Day 15: distinct from planned - never conflated
    actual_end: Optional[date] = None
    depends_on_stage_ids: List[str] = field(default_factory=list)
    required_specialization: str = ""  # e.g. "Structural Engineer" - free text, not fabricated
    required_labour_skill: str = ""
    required_materials: List[str] = field(default_factory=list)
    notes: str = ""
    created_at: datetime = field(default_factory=now)
    updated_at: datetime = field(default_factory=now)


@dataclass
class Project:
    project_id: str = field(default_factory=new_id)
    owner_user_id: str = ""
    name: str = ""
    project_type: ProjectType = ProjectType.NEW_CONSTRUCTION
    location: str = ""
    dimensions: Dimensions = field(default_factory=Dimensions)
    bedrooms: int = 0
    required_spaces: List[str] = field(default_factory=list)
    construction_requirements: str = ""
    budget: Optional[float] = None
    timeline_months: Optional[int] = None
    special_requirements: str = ""
    status: ProjectStatus = ProjectStatus.PLANNING
    created_at: datetime = field(default_factory=now)
    updated_at: datetime = field(default_factory=now)


# ---------------------------------------------------------------------------
# Day 16 - Engineer/Labour Stage Assignments
# ---------------------------------------------------------------------------

class AssignmentStatus(str, Enum):
    ACTIVE = "Active"
    REMOVED = "Removed"


@dataclass
class StageAssignment:
    """Stores only a reference + snapshot (name, availability at
    assignment time) - never a duplicate profile. The full Engineer/
    LabourTeam record stays owned by app.resources; this just links a
    stage to one."""
    assignment_id: str = field(default_factory=new_id)
    project_id: str = ""
    stage_id: str = ""
    resource_type: str = ""  # "engineer" | "labour_team"
    resource_id: str = ""
    resource_name: str = ""  # snapshot, for display without a cross-module lookup
    status: AssignmentStatus = AssignmentStatus.ACTIVE
    conflict_warning: Optional[str] = None
    created_at: datetime = field(default_factory=now)
    updated_at: datetime = field(default_factory=now)
