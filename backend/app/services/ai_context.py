"""
ILLAM Backend - AI Context Builder
backend/app/services/ai_context.py

Day 17. Pure aggregation - reuses app.projects and app.resources
repositories (no duplicate models). Deterministic, JSON-serializable,
never invents data: missing fields are explicit None/"unknown", not
guessed.
"""

from __future__ import annotations

from datetime import date
from typing import Optional

from app.projects.repository import NotFoundError as ProjectNotFoundError, ProjectRepository
from app.resources.repository import NotFoundError as ResourceNotFoundError


class ContextBuildError(Exception):
    """Raised when a project context cannot be built (e.g. invalid project ID)."""


def _resource_name(resource_repo, resource_type: str, resource_id: str) -> str:
    """Best-effort name lookup; never invents a name - falls back to an
    explicit 'unknown' marker if the resource was removed/unavailable."""
    try:
        if resource_type == "engineer":
            return resource_repo.get_engineer(resource_id).full_name
        return resource_repo.get_labour_team(resource_id).team_name
    except ResourceNotFoundError:
        return "unknown (resource no longer available)"


def build_ai_context(
    project_id: str, project_repo: ProjectRepository, resource_repo,
    reference_date: Optional[date] = None,
) -> dict:
    """project_id -> one normalized, JSON-serializable AI context dict.
    Task 2: deterministic - same inputs always produce the same output
    (reference_date is injectable for testability, mirrors scheduling.py's
    is_delayed pattern rather than calling date.today() internally)."""
    if reference_date is None:
        reference_date = date.today()

    try:
        project = project_repo.get_project(project_id)
    except ProjectNotFoundError as exc:
        raise ContextBuildError(f"Project {project_id} not found") from exc

    schedule = project_repo.get_schedule(project_id, reference_date)
    stages = schedule["stages"]
    timeline = schedule["timeline"]
    progress = schedule["progress"]

    current_stage = next((s for s in stages if s.stage_id == progress["current_stage"]), None)
    current_index = stages.index(current_stage) if current_stage else None
    upcoming_stage = stages[current_index + 1] if current_index is not None and current_index + 1 < len(stages) else None

    stage_context = []
    for s in stages:
        assignments = project_repo.list_assignments_for_stage(s.stage_id)
        stage_context.append({
            "name": s.name,
            "status": s.status.value,
            "planned_start": s.planned_start.isoformat() if s.planned_start else None,
            "planned_end": s.planned_end.isoformat() if s.planned_end else None,
            "actual_start": s.actual_start.isoformat() if s.actual_start else None,
            "actual_end": s.actual_end.isoformat() if s.actual_end else None,
            "depends_on": [
                next((d.name for d in stages if d.stage_id == dep_id), "unknown")
                for dep_id in s.depends_on_stage_ids
            ],
            "required_materials": s.required_materials or [],
            "assigned_engineer": next(
                (_resource_name(resource_repo, "engineer", a.resource_id) for a in assignments if a.resource_type == "engineer"),
                None,
            ),
            "assigned_labour_team": next(
                (_resource_name(resource_repo, "labour_team", a.resource_id) for a in assignments if a.resource_type == "labour_team"),
                None,
            ),
        })

    return {
        "project": {
            "name": project.name,
            "project_type": project.project_type.value,
            "location": project.location,
            "dimensions": {
                "plot_length_ft": project.dimensions.plot_length_ft,
                "plot_width_ft": project.dimensions.plot_width_ft,
                "built_up_length_ft": project.dimensions.built_up_length_ft,
                "built_up_width_ft": project.dimensions.built_up_width_ft,
                "floors": project.dimensions.floors,
            },
            "bedrooms": project.bedrooms,
            "budget": project.budget,
            "timeline_months": project.timeline_months,
            "status": project.status.value,
        },
        "schedule": {
            "overall_progress_percent": progress["overall_percentage"],
            "current_stage": current_stage.name if current_stage else None,
            "upcoming_stage": upcoming_stage.name if upcoming_stage else None,
            "planned_start": timeline["planned_start"].isoformat() if timeline["planned_start"] else None,
            "planned_end": timeline["planned_end"].isoformat() if timeline["planned_end"] else None,
            "duration_days": timeline["duration_days"],
            "delayed_stage_names": [
                s.name for s in stages if s.stage_id in progress["delayed_stages"]
            ],
            "stages": stage_context,
        },
    }


def format_prompt_context(context: dict, user_question: str) -> str:
    """Day 17 Task 4: model-agnostic prompt formatter for Day 18. Clear
    section separation; user input is placed ONLY in USER QUESTION, never
    merged into SYSTEM RULES (Task 4: 'do not put user input directly
    into trusted system instructions')."""
    p = context["project"]
    s = context["schedule"]

    system_rules = (
        "You are ILLAM's construction assistant. Use only the PROJECT/SCHEDULE/"
        "RESOURCE/ASSIGNMENT context below. Never invent prices, availability, "
        "or professional credentials. This output is not a legally approved "
        "architectural or structural drawing; engineering/structural decisions "
        "require licensed-professional approval."
    )

    project_context = (
        f"Name: {p['name']} | Type: {p['project_type']} | Location: {p['location']}\n"
        f"Dimensions: {p['dimensions']}\n"
        f"Bedrooms: {p['bedrooms']} | Budget: {p['budget']} | Timeline (months): {p['timeline_months']}\n"
        f"Status: {p['status']}"
    )

    schedule_context = (
        f"Progress: {s['overall_progress_percent']}% | Current stage: {s['current_stage']} | "
        f"Upcoming stage: {s['upcoming_stage']}\n"
        f"Planned window: {s['planned_start']} to {s['planned_end']} ({s['duration_days']} days)\n"
        f"Delayed stages: {s['delayed_stage_names'] or 'none'}"
    )

    resource_lines = []
    assignment_lines = []
    for stage in s["stages"]:
        if stage["required_materials"]:
            resource_lines.append(f"{stage['name']}: materials needed = {stage['required_materials']}")
        if stage["assigned_engineer"] or stage["assigned_labour_team"]:
            assignment_lines.append(
                f"{stage['name']}: engineer={stage['assigned_engineer'] or 'unassigned'}, "
                f"labour={stage['assigned_labour_team'] or 'unassigned'}"
            )

    resource_context = "\n".join(resource_lines) or "No material requirements recorded yet."
    assignment_context = "\n".join(assignment_lines) or "No engineer/labour assignments recorded yet."

    return (
        f"SYSTEM RULES:\n{system_rules}\n\n"
        f"PROJECT CONTEXT:\n{project_context}\n\n"
        f"SCHEDULE CONTEXT:\n{schedule_context}\n\n"
        f"RESOURCE CONTEXT:\n{resource_context}\n\n"
        f"ASSIGNMENT CONTEXT:\n{assignment_context}\n\n"
        f"USER QUESTION:\n{user_question}"
    )
