"""
ILLAM Backend - Project Repository
backend/app/projects/repository.py

In-memory repository matching app/resources/repository.py's pattern
exactly (same exception classes conceptually, same ownership-check style).
"""

from typing import Dict, List

from .models import (
    ConstructionStage,
    DEFAULT_STAGE_TEMPLATE,
    AssignmentStatus,
    Project,
    StageAssignment,
    StageStatus,
    now,
)
from . import scheduling
from .scheduling import ScheduleValidationError


class ValidationError(Exception):
    """Raised when project/stage input data fails required-field or
    range validation (Task 1: 'validate required fields')."""


class NotFoundError(Exception):
    pass


class AssignmentConflictError(Exception):
    """Day 16: raised when an assignment would create an obvious
    availability/schedule conflict."""


class AuthorizationError(Exception):
    pass


# Valid stage status transitions - mirrors the request-status transition
# map pattern from app/resources/models.py's VALID_REQUEST_TRANSITIONS.
VALID_STAGE_TRANSITIONS = {
    StageStatus.NOT_STARTED: {StageStatus.IN_PROGRESS, StageStatus.DELAYED},
    StageStatus.IN_PROGRESS: {StageStatus.COMPLETE, StageStatus.DELAYED},
    StageStatus.DELAYED: {StageStatus.IN_PROGRESS, StageStatus.COMPLETE},
    StageStatus.COMPLETE: set(),  # terminal
}


def validate_project(project: Project) -> None:
    if not project.name or not project.name.strip():
        raise ValidationError("Project name is required.")
    if not project.location or not project.location.strip():
        raise ValidationError("Location is required.")
    if project.budget is None or project.budget <= 0:
        raise ValidationError("Target budget must be a positive number.")
    if project.dimensions.floors is not None and project.dimensions.floors < 1:
        raise ValidationError("Number of floors must be at least 1.")
    if project.bedrooms is not None and project.bedrooms < 0:
        raise ValidationError("Bedrooms cannot be negative.")
    if project.timeline_months is not None and project.timeline_months <= 0:
        raise ValidationError("Preferred completion timeline must be a positive number of months.")


class ProjectRepository:
    def __init__(self):
        self._projects: Dict[str, Project] = {}
        self._stages: Dict[str, ConstructionStage] = {}
        self._assignments: Dict[str, StageAssignment] = {}

    def create_project(self, project: Project, acting_user_id: str) -> Project:
        validate_project(project)
        project.owner_user_id = acting_user_id
        self._projects[project.project_id] = project

        # Task 3: auto-generate the default stage set from the data-driven
        # template. BUG FIX (Day 15 audit): depends_on_stage_ids was never
        # populated here, silently defeating dependency validation for
        # every real project. Fixed to chain each stage to its immediate
        # predecessor (sequential default, per architecture).
        previous_stage_id = None
        for i, stage_name in enumerate(DEFAULT_STAGE_TEMPLATE):
            stage = ConstructionStage(
                project_id=project.project_id,
                name=stage_name,
                sequence_order=i,
                depends_on_stage_ids=[previous_stage_id] if previous_stage_id else [],
            )
            self._stages[stage.stage_id] = stage
            previous_stage_id = stage.stage_id

        return project

    def get_project(self, project_id: str) -> Project:
        p = self._projects.get(project_id)
        if p is None:
            raise NotFoundError(f"Project {project_id} not found")
        return p

    def list_projects_for_owner(self, owner_user_id: str) -> List[Project]:
        return [p for p in self._projects.values() if p.owner_user_id == owner_user_id]

    def update_project(self, project_id: str, updates: dict, acting_user_id: str) -> Project:
        project = self.get_project(project_id)
        if project.owner_user_id != acting_user_id:
            raise AuthorizationError("Only the project owner may update this project.")
        for key, value in updates.items():
            if hasattr(project, key):
                setattr(project, key, value)
        validate_project(project)
        project.updated_at = now()
        return project

    def list_stages_for_project(self, project_id: str) -> List[ConstructionStage]:
        self.get_project(project_id)  # raises NotFoundError if the project doesn't exist
        stages = [s for s in self._stages.values() if s.project_id == project_id]
        return sorted(stages, key=lambda s: s.sequence_order)

    def get_stage(self, stage_id: str) -> ConstructionStage:
        s = self._stages.get(stage_id)
        if s is None:
            raise NotFoundError(f"Stage {stage_id} not found")
        return s

    def get_current_stage(self, project_id: str) -> ConstructionStage | None:
        """First stage that is not yet Complete, in sequence order - used
        by the dashboard's 'Current stage' / 'Next stage' display."""
        stages = self.list_stages_for_project(project_id)
        for s in stages:
            if s.status != StageStatus.COMPLETE:
                return s
        return stages[-1] if stages else None

    def update_stage_status(self, stage_id: str, new_status: StageStatus, acting_user_id: str) -> ConstructionStage:
        stage = self.get_stage(stage_id)
        project = self.get_project(stage.project_id)
        if project.owner_user_id != acting_user_id:
            raise AuthorizationError("Only the project owner may update stage status.")

        if new_status not in VALID_STAGE_TRANSITIONS.get(stage.status, set()) and new_status != stage.status:
            raise ValidationError(f"Cannot move stage from {stage.status.value} to {new_status.value}.")

        stage.status = new_status
        stage.updated_at = now()
        return stage

    # ------------------------------------------------------------------
    # Day 15 - Scheduling
    # ------------------------------------------------------------------

    def update_stage_schedule(self, stage_id: str, updates: dict, acting_user_id: str) -> ConstructionStage:
        """Task 6: reschedule a stage's planned/actual dates, with full
        validation (date-range sanity + dependency ordering) before
        anything is written - an invalid update raises and leaves the
        stage completely unchanged, per 'do not silently accept invalid
        schedules'."""
        stage = self.get_stage(stage_id)
        project = self.get_project(stage.project_id)
        if project.owner_user_id != acting_user_id:
            raise AuthorizationError("Only the project owner may reschedule this stage.")

        proposed_planned_start = updates.get("planned_start", stage.planned_start)
        proposed_planned_end = updates.get("planned_end", stage.planned_end)
        proposed_actual_start = updates.get("actual_start", stage.actual_start)
        proposed_actual_end = updates.get("actual_end", stage.actual_end)

        scheduling.validate_date_range(proposed_planned_start, proposed_planned_end)
        scheduling.validate_date_range(proposed_actual_start, proposed_actual_end)

        if "planned_start" in updates:
            all_stages = self.list_stages_for_project(stage.project_id)
            scheduling.validate_dependency_start(stage, all_stages, proposed_planned_start)

        for field_name, value in updates.items():
            if hasattr(stage, field_name):
                setattr(stage, field_name, value)
        stage.updated_at = now()
        return stage

    def get_schedule(self, project_id: str, reference_date) -> dict:
        """Task 3/5: single call returning everything the Schedule UI
        needs - stages (with computed duration), timeline, progress,
        and delay flags - all derived from stored data, nothing invented."""
        self.get_project(project_id)  # raises NotFoundError if missing
        stages = self.list_stages_for_project(project_id)
        timeline = scheduling.calculate_project_timeline(stages)
        progress = scheduling.calculate_schedule_progress(stages, reference_date)
        return {"stages": stages, "timeline": timeline, "progress": progress}

    # ------------------------------------------------------------------
    # Day 16 - Engineer/Labour Stage Assignments
    # ------------------------------------------------------------------

    def create_assignment(
        self, stage_id: str, resource_type: str, resource_id: str, resource_name: str,
        resource_is_unavailable: bool, acting_user_id: str,
    ) -> StageAssignment:
        stage = self.get_stage(stage_id)  # raises NotFoundError
        project = self.get_project(stage.project_id)
        if project.owner_user_id != acting_user_id:
            raise AuthorizationError("Only the project owner may assign resources.")

        if resource_is_unavailable:
            raise AssignmentConflictError(f"{resource_name} is marked Unavailable and cannot be assigned.")

        existing = [
            a for a in self._assignments.values()
            if a.stage_id == stage_id and a.resource_id == resource_id and a.status == AssignmentStatus.ACTIVE
        ]
        if existing:
            raise ValidationError(f"{resource_name} is already assigned to this stage.")

        # Obvious overlap conflict: same resource already actively assigned
        # to another stage (in THIS project OR ANY other project) whose
        # planned dates overlap (prevents cross-project double booking).
        if stage.planned_start and stage.planned_end:
            for a in self._assignments.values():
                if a.resource_id != resource_id or a.status != AssignmentStatus.ACTIVE:
                    continue
                other_stage = self._stages.get(a.stage_id)
                if not other_stage or not other_stage.planned_start or not other_stage.planned_end:
                    continue
                if stage.planned_start <= other_stage.planned_end and other_stage.planned_start <= stage.planned_end:
                    scope = "this project" if a.project_id == project.project_id else "another project"
                    raise AssignmentConflictError(
                        f"{resource_name} is already assigned to \"{other_stage.name}\" ({scope}) with overlapping planned dates."
                    )

        assignment = StageAssignment(
            project_id=project.project_id, stage_id=stage_id, resource_type=resource_type,
            resource_id=resource_id, resource_name=resource_name,
        )
        self._assignments[assignment.assignment_id] = assignment
        return assignment

    def get_assignment(self, assignment_id: str) -> StageAssignment:
        a = self._assignments.get(assignment_id)
        if a is None:
            raise NotFoundError(f"Assignment {assignment_id} not found")
        return a

    def list_assignments_for_stage(self, stage_id: str) -> List[StageAssignment]:
        return [a for a in self._assignments.values() if a.stage_id == stage_id and a.status == AssignmentStatus.ACTIVE]

    def list_assignments_for_project(self, project_id: str) -> List[StageAssignment]:
        return [a for a in self._assignments.values() if a.project_id == project_id and a.status == AssignmentStatus.ACTIVE]

    def remove_assignment(self, assignment_id: str, acting_user_id: str) -> StageAssignment:
        assignment = self.get_assignment(assignment_id)
        project = self.get_project(assignment.project_id)
        if project.owner_user_id != acting_user_id:
            raise AuthorizationError("Only the project owner may remove an assignment.")
        assignment.status = AssignmentStatus.REMOVED
        assignment.updated_at = now()
        return assignment
