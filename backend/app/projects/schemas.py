"""backend/app/projects/schemas.py - Day 14"""

from typing import List, Optional

from pydantic import BaseModel


class DimensionsIn(BaseModel):
    plot_length_ft: Optional[float] = None
    plot_width_ft: Optional[float] = None
    built_up_length_ft: Optional[float] = None
    built_up_width_ft: Optional[float] = None
    floors: int = 1


class ProjectCreate(BaseModel):
    name: str
    project_type: str = "New Construction"
    location: str
    dimensions: DimensionsIn = DimensionsIn()
    bedrooms: int = 0
    required_spaces: List[str] = []
    construction_requirements: str = ""
    budget: Optional[float] = None
    timeline_months: Optional[int] = None
    special_requirements: str = ""


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    location: Optional[str] = None
    budget: Optional[float] = None
    timeline_months: Optional[int] = None
    construction_requirements: Optional[str] = None
    special_requirements: Optional[str] = None
    status: Optional[str] = None


class StageStatusUpdate(BaseModel):
    status: str


class StageScheduleUpdate(BaseModel):
    """Day 15 Task 6. Dates as ISO strings (not `date` type) so a
    partial update (e.g. only planned_end) doesn't require sending every
    field - matches the PATCH-partial-update convention used elsewhere
    in this codebase (e.g. resources/schemas.py's *Update models)."""
    planned_start: Optional[str] = None
    planned_end: Optional[str] = None
    actual_start: Optional[str] = None
    actual_end: Optional[str] = None


class AssignmentCreate(BaseModel):
    resource_type: str  # "engineer" | "labour_team"
    resource_id: str
