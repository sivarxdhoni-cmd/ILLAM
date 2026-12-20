"""
ILLAM Backend - Construction Scheduling Logic
backend/app/projects/scheduling.py

Day 15. Pure, deterministic functions operating on ConstructionStage
lists - kept separate from repository.py (which owns storage/ownership
checks) so the scheduling RULES can be unit-tested with plain data,
with no repository/storage involved at all.

Extends ConstructionStage with actual_start/actual_end (added to
models.py) - everything else (planned_start/end, status, dependencies,
required_specialization/labour/materials, notes) already existed from
Day 14 and is reused as-is, not duplicated.
"""

from __future__ import annotations

from datetime import date
from typing import List, Optional

from .models import ConstructionStage, StageStatus


class ScheduleValidationError(Exception):
    """Raised when a proposed schedule change violates a scheduling rule
    (Task 4/6: 'do not silently accept invalid schedules')."""


def validate_date_range(start: Optional[date], end: Optional[date]) -> None:
    """Task 4: end date cannot be before start date. Applies identically
    to planned and actual date pairs - called with whichever pair is
    being updated."""
    if start is not None and end is not None and end < start:
        raise ScheduleValidationError("End date cannot be before start date.")


def validate_dependency_start(
    stage: ConstructionStage, all_stages: List[ConstructionStage], proposed_start: Optional[date]
) -> None:
    """Task 4: a stage cannot be scheduled to start before its
    predecessor stages are completed or have a planned end on or before
    that date. Deliberately checks planned_end (not actual_end) so a
    customer can plan ahead before predecessor work actually finishes -
    but if a predecessor has no planned_end at all yet, that's flagged
    too, since starting a dependent stage with an unscheduled
    predecessor is exactly the kind of silently-accepted bad schedule
    this task forbids.
    """
    if proposed_start is None or not stage.depends_on_stage_ids:
        return

    stages_by_id = {s.stage_id: s for s in all_stages}
    for dep_id in stage.depends_on_stage_ids:
        predecessor = stages_by_id.get(dep_id)
        if predecessor is None:
            continue  # dangling dependency reference - not this function's concern

        if predecessor.status == StageStatus.COMPLETE:
            continue  # predecessor done - any start date is fine

        if predecessor.planned_end is None:
            raise ScheduleValidationError(
                f'"{stage.name}" depends on "{predecessor.name}", which has no planned end date yet.'
            )
        if proposed_start < predecessor.planned_end:
            raise ScheduleValidationError(
                f'"{stage.name}" cannot start ({proposed_start}) before its dependency '
                f'"{predecessor.name}" is planned to end ({predecessor.planned_end}).'
            )


def calculate_duration_days(start: Optional[date], end: Optional[date]) -> Optional[int]:
    """Task 4: calculate duration automatically. Returns None (not 0 or
    a fabricated guess) when either date is missing."""
    if start is None or end is None:
        return None
    return (end - start).days


def is_delayed(stage: ConstructionStage, reference_date: date) -> bool:
    """Task 4: flag delayed stages. Deterministic and testable - takes
    `reference_date` explicitly rather than calling date.today() inside,
    so tests never depend on the wall clock. A stage counts as delayed
    if it's explicitly marked Delayed, OR if it has a planned_end in the
    past and isn't yet Complete (an auto-detected delay the customer
    hasn't manually flagged)."""
    if stage.status == StageStatus.DELAYED:
        return True
    if stage.status == StageStatus.COMPLETE:
        return False
    if stage.planned_end is not None and stage.planned_end < reference_date:
        return True
    return False


def calculate_project_timeline(stages: List[ConstructionStage]) -> dict:
    """Task 4: calculate overall project timeline from stages. Returns
    None fields rather than fabricated dates when data is incomplete -
    e.g. a brand-new project with no planned dates yet returns
    start=None, end=None, duration_days=None, not today's date."""
    planned_starts = [s.planned_start for s in stages if s.planned_start is not None]
    planned_ends = [s.planned_end for s in stages if s.planned_end is not None]

    timeline_start = min(planned_starts) if planned_starts else None
    timeline_end = max(planned_ends) if planned_ends else None

    return {
        "planned_start": timeline_start,
        "planned_end": timeline_end,
        "duration_days": calculate_duration_days(timeline_start, timeline_end),
    }


def calculate_schedule_progress(stages: List[ConstructionStage], reference_date: date) -> dict:
    """Task 4/9: schedule progress - both a simple completion-ratio
    percentage (never fabricated: 0 for an empty stage list, not a
    division-by-zero crash or a guessed number) and the list of stages
    currently flagged delayed, upcoming, and completed."""
    if not stages:
        return {
            "overall_percentage": 0, "completed_stages": [], "delayed_stages": [],
            "upcoming_stages": [], "current_stage": None,
        }

    completed = [s for s in stages if s.status == StageStatus.COMPLETE]
    delayed = [s for s in stages if is_delayed(s, reference_date)]
    upcoming = [s for s in stages if s.status == StageStatus.NOT_STARTED and s not in delayed]

    current_stage = next((s for s in stages if s.status in (StageStatus.IN_PROGRESS, StageStatus.DELAYED)), None)
    if current_stage is None:
        current_stage = next((s for s in stages if s.status == StageStatus.NOT_STARTED), None)

    overall_percentage = round((len(completed) / len(stages)) * 100)

    return {
        "overall_percentage": overall_percentage,
        "completed_stages": [s.stage_id for s in completed],
        "delayed_stages": [s.stage_id for s in delayed],
        "upcoming_stages": [s.stage_id for s in upcoming],
        "current_stage": current_stage.stage_id if current_stage else None,
    }
