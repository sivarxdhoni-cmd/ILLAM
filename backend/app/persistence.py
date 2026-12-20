"""
ILLAM Backend - SQLite Persistence Bridge
backend/app/persistence.py

Serializes/deserializes the existing pure-Python dataclasses from
app.resources and app.projects into SQLite so restarts preserve all data
without breaking the existing stdlib unit tests.
"""

from __future__ import annotations

from dataclasses import asdict
from datetime import date, datetime
from enum import Enum
from typing import Any

from app.db import dumps, get_conn, loads, utc_now_iso
from app.projects.models import (
    AssignmentStatus,
    ConstructionStage,
    Dimensions,
    Project,
    ProjectStatus,
    ProjectType,
    StageAssignment,
    StageStatus,
)
from app.resources.models import (
    AvailabilityRecord,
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


def _json_default(obj: Any):
    if isinstance(obj, Enum):
        return obj.value
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    raise TypeError(f"Not serializable: {type(obj)}")


def _parse_dt(value: Any) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value))


def _parse_date(value: Any) -> date | None:
    if not value:
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    return date.fromisoformat(str(value)[:10])


def _dump_dc(obj: Any) -> str:
    import json

    return json.dumps(asdict(obj), default=_json_default)


def _loc_from(d: dict | None) -> Location | None:
    if not d:
        return None
    return Location(
        latitude=float(d["latitude"]),
        longitude=float(d["longitude"]),
        address_text=d.get("address_text", ""),
        city=d.get("city", ""),
        district=d.get("district", ""),
        state=d.get("state", ""),
        country=d.get("country", ""),
        is_approximate=bool(d.get("is_approximate", True)),
    )


def _avail_from(d: dict | None) -> AvailabilityRecord:
    if not d:
        return AvailabilityRecord(status=AvailabilityStatus.UNAVAILABLE)
    return AvailabilityRecord(
        status=AvailabilityStatus(d.get("status", AvailabilityStatus.UNAVAILABLE.value)),
        current_project_ref=d.get("current_project_ref"),
        expected_completion=_parse_dt(d.get("expected_completion")),
        next_available_date=_parse_dt(d.get("next_available_date")),
        notes=d.get("notes", ""),
        is_demo_data=bool(d.get("is_demo_data", False)),
        updated_at=_parse_dt(d.get("updated_at")) or datetime.now(),
    )


# ---------------------------------------------------------------------------
# Resource Repository persistence
# ---------------------------------------------------------------------------

def save_supplier(s: Supplier) -> None:
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO suppliers (supplier_id, owner_user_id, business_name, contact_info, payload_json, verification_status, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(supplier_id) DO UPDATE SET
                 owner_user_id=excluded.owner_user_id,
                 business_name=excluded.business_name,
                 contact_info=excluded.contact_info,
                 payload_json=excluded.payload_json,
                 verification_status=excluded.verification_status,
                 updated_at=excluded.updated_at""",
            (
                s.supplier_id, s.owner_user_id, s.business_name, s.contact_info,
                _dump_dc(s), s.verification_status.value,
                s.created_at.isoformat(), s.updated_at.isoformat(),
            ),
        )


def save_engineer(e: Engineer) -> None:
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO engineers (engineer_id, owner_user_id, full_name, contact_info, payload_json, verification_status, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(engineer_id) DO UPDATE SET
                 owner_user_id=excluded.owner_user_id,
                 full_name=excluded.full_name,
                 contact_info=excluded.contact_info,
                 payload_json=excluded.payload_json,
                 verification_status=excluded.verification_status,
                 updated_at=excluded.updated_at""",
            (
                e.engineer_id, e.owner_user_id, e.full_name, e.contact_info,
                _dump_dc(e), e.verification_status.value,
                e.created_at.isoformat(), e.updated_at.isoformat(),
            ),
        )


def save_labour_team(t: LabourTeam) -> None:
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO labour_teams (team_id, owner_user_id, team_name, contact_info, payload_json, verification_status, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(team_id) DO UPDATE SET
                 owner_user_id=excluded.owner_user_id,
                 team_name=excluded.team_name,
                 contact_info=excluded.contact_info,
                 payload_json=excluded.payload_json,
                 verification_status=excluded.verification_status,
                 updated_at=excluded.updated_at""",
            (
                t.team_id, t.owner_user_id, t.team_name, t.contact_info,
                _dump_dc(t), t.verification_status.value,
                t.created_at.isoformat(), t.updated_at.isoformat(),
            ),
        )


def save_request(r: ResourceRequest) -> None:
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO resource_requests (request_id, project_id, resource_type, resource_id, requested_by, status, payload_json, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(request_id) DO UPDATE SET
                 status=excluded.status,
                 payload_json=excluded.payload_json,
                 updated_at=excluded.updated_at""",
            (
                r.request_id, r.project_id, r.resource_type.value, r.resource_id,
                r.requested_by, r.status.value, _dump_dc(r),
                r.created_at.isoformat(), r.updated_at.isoformat(),
            ),
        )


def load_resources_into(repo) -> None:
    repo._suppliers.clear()
    repo._engineers.clear()
    repo._labour_teams.clear()
    repo._requests.clear()

    with get_conn() as conn:
        for row in conn.execute("SELECT payload_json FROM suppliers").fetchall():
            d = loads(row["payload_json"], {})
            materials = [
                MaterialListing(
                    material_id=m["material_id"],
                    category=MaterialCategory(m["category"]),
                    product_name=m["product_name"],
                    unit=m["unit"],
                    price=m.get("price"),
                    quality_notes=m.get("quality_notes", ""),
                    quality_evidence_source=m.get("quality_evidence_source"),
                    availability_status=AvailabilityStatus(m.get("availability_status", AvailabilityStatus.UNAVAILABLE.value)),
                    minimum_order_quantity=m.get("minimum_order_quantity"),
                    delivery_available=bool(m.get("delivery_available", False)),
                    updated_at=_parse_dt(m.get("updated_at")) or datetime.now(),
                    is_demo_data=bool(m.get("is_demo_data", False)),
                )
                for m in d.get("materials", [])
            ]
            s = Supplier(
                supplier_id=d["supplier_id"],
                owner_user_id=d.get("owner_user_id", ""),
                business_name=d.get("business_name", ""),
                contact_info=d.get("contact_info", ""),
                location=_loc_from(d.get("location")),
                materials=materials,
                rating=d.get("rating"),
                review_count=int(d.get("review_count", 0)),
                verification_status=VerificationStatus(d.get("verification_status", VerificationStatus.PENDING_VERIFICATION.value)),
                created_at=_parse_dt(d.get("created_at")) or datetime.now(),
                updated_at=_parse_dt(d.get("updated_at")) or datetime.now(),
            )
            repo._suppliers[s.supplier_id] = s

        for row in conn.execute("SELECT payload_json FROM engineers").fetchall():
            d = loads(row["payload_json"], {})
            e = Engineer(
                engineer_id=d["engineer_id"],
                owner_user_id=d.get("owner_user_id", ""),
                full_name=d.get("full_name", ""),
                contact_info=d.get("contact_info", ""),
                specialization=EngineerSpecialization(d.get("specialization", EngineerSpecialization.OTHER.value)),
                experience_years=float(d.get("experience_years", 0.0)),
                location=_loc_from(d.get("location")),
                service_radius_km=float(d.get("service_radius_km", 25.0)),
                portfolio_summary=d.get("portfolio_summary", ""),
                budget_min=d.get("budget_min"),
                budget_max=d.get("budget_max"),
                rating=d.get("rating"),
                review_count=int(d.get("review_count", 0)),
                verification_status=VerificationStatus(d.get("verification_status", VerificationStatus.PENDING_VERIFICATION.value)),
                availability=_avail_from(d.get("availability")),
                created_at=_parse_dt(d.get("created_at")) or datetime.now(),
                updated_at=_parse_dt(d.get("updated_at")) or datetime.now(),
            )
            repo._engineers[e.engineer_id] = e

        for row in conn.execute("SELECT payload_json FROM labour_teams").fetchall():
            d = loads(row["payload_json"], {})
            t = LabourTeam(
                team_id=d["team_id"],
                owner_user_id=d.get("owner_user_id", ""),
                labour_head_name=d.get("labour_head_name", ""),
                contact_info=d.get("contact_info", ""),
                team_name=d.get("team_name", ""),
                skills=[LabourSkill(sk) for sk in d.get("skills", [])],
                team_size=int(d.get("team_size", 0)),
                location=_loc_from(d.get("location")),
                service_radius_km=float(d.get("service_radius_km", 25.0)),
                experience_years=float(d.get("experience_years", 0.0)),
                budget_min=d.get("budget_min"),
                budget_max=d.get("budget_max"),
                rating=d.get("rating"),
                review_count=int(d.get("review_count", 0)),
                verification_status=VerificationStatus(d.get("verification_status", VerificationStatus.PENDING_VERIFICATION.value)),
                availability=_avail_from(d.get("availability")),
                created_at=_parse_dt(d.get("created_at")) or datetime.now(),
                updated_at=_parse_dt(d.get("updated_at")) or datetime.now(),
            )
            repo._labour_teams[t.team_id] = t

        for row in conn.execute("SELECT payload_json FROM resource_requests").fetchall():
            d = loads(row["payload_json"], {})
            r = ResourceRequest(
                request_id=d["request_id"],
                project_id=d.get("project_id", ""),
                stage=d.get("stage", ""),
                resource_type=ResourceType(d.get("resource_type", ResourceType.ENGINEER.value)),
                resource_id=d.get("resource_id", ""),
                requested_by=d.get("requested_by", ""),
                required_from=_parse_dt(d.get("required_from")),
                required_until=_parse_dt(d.get("required_until")),
                budget=d.get("budget"),
                notes=d.get("notes", ""),
                status=RequestStatus(d.get("status", RequestStatus.PENDING.value)),
                created_at=_parse_dt(d.get("created_at")) or datetime.now(),
                updated_at=_parse_dt(d.get("updated_at")) or datetime.now(),
            )
            repo._requests[r.request_id] = r


# ---------------------------------------------------------------------------
# Project Repository persistence
# ---------------------------------------------------------------------------

def save_project(p: Project) -> None:
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO projects (project_id, owner_user_id, name, status, payload_json, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(project_id) DO UPDATE SET
                 name=excluded.name,
                 status=excluded.status,
                 payload_json=excluded.payload_json,
                 updated_at=excluded.updated_at""",
            (
                p.project_id, p.owner_user_id, p.name, p.status.value,
                _dump_dc(p), p.created_at.isoformat(), p.updated_at.isoformat(),
            ),
        )


def save_stage(s: ConstructionStage) -> None:
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO construction_stages (stage_id, project_id, sequence_order, status, payload_json, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(stage_id) DO UPDATE SET
                 status=excluded.status,
                 payload_json=excluded.payload_json,
                 updated_at=excluded.updated_at""",
            (
                s.stage_id, s.project_id, s.sequence_order, s.status.value,
                _dump_dc(s), s.created_at.isoformat(), s.updated_at.isoformat(),
            ),
        )


def save_assignment(a: StageAssignment) -> None:
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO stage_assignments (assignment_id, project_id, stage_id, resource_type, resource_id, status, payload_json, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(assignment_id) DO UPDATE SET
                 status=excluded.status,
                 payload_json=excluded.payload_json,
                 updated_at=excluded.updated_at""",
            (
                a.assignment_id, a.project_id, a.stage_id, a.resource_type,
                a.resource_id, a.status.value, _dump_dc(a),
                a.created_at.isoformat(), a.updated_at.isoformat(),
            ),
        )


def load_projects_into(repo) -> None:
    repo._projects.clear()
    repo._stages.clear()
    repo._assignments.clear()

    with get_conn() as conn:
        for row in conn.execute("SELECT payload_json FROM projects").fetchall():
            d = loads(row["payload_json"], {})
            dim = d.get("dimensions") or {}
            p = Project(
                project_id=d["project_id"],
                owner_user_id=d.get("owner_user_id", ""),
                name=d.get("name", ""),
                project_type=ProjectType(d.get("project_type", ProjectType.NEW_CONSTRUCTION.value)),
                location=d.get("location", ""),
                dimensions=Dimensions(
                    plot_length_ft=dim.get("plot_length_ft"),
                    plot_width_ft=dim.get("plot_width_ft"),
                    built_up_length_ft=dim.get("built_up_length_ft"),
                    built_up_width_ft=dim.get("built_up_width_ft"),
                    floors=int(dim.get("floors", 1)),
                ),
                bedrooms=int(d.get("bedrooms", 0)),
                required_spaces=list(d.get("required_spaces", [])),
                construction_requirements=d.get("construction_requirements", ""),
                budget=d.get("budget"),
                timeline_months=d.get("timeline_months"),
                special_requirements=d.get("special_requirements", ""),
                status=ProjectStatus(d.get("status", ProjectStatus.PLANNING.value)),
                created_at=_parse_dt(d.get("created_at")) or datetime.now(),
                updated_at=_parse_dt(d.get("updated_at")) or datetime.now(),
            )
            repo._projects[p.project_id] = p

        for row in conn.execute("SELECT payload_json FROM construction_stages").fetchall():
            d = loads(row["payload_json"], {})
            s = ConstructionStage(
                stage_id=d["stage_id"],
                project_id=d.get("project_id", ""),
                name=d.get("name", ""),
                sequence_order=int(d.get("sequence_order", 0)),
                status=StageStatus(d.get("status", StageStatus.NOT_STARTED.value)),
                planned_start=_parse_date(d.get("planned_start")),
                planned_end=_parse_date(d.get("planned_end")),
                actual_start=_parse_date(d.get("actual_start")),
                actual_end=_parse_date(d.get("actual_end")),
                depends_on_stage_ids=list(d.get("depends_on_stage_ids", [])),
                required_specialization=d.get("required_specialization", ""),
                required_labour_skill=d.get("required_labour_skill", ""),
                required_materials=list(d.get("required_materials", [])),
                notes=d.get("notes", ""),
                created_at=_parse_dt(d.get("created_at")) or datetime.now(),
                updated_at=_parse_dt(d.get("updated_at")) or datetime.now(),
            )
            repo._stages[s.stage_id] = s

        for row in conn.execute("SELECT payload_json FROM stage_assignments").fetchall():
            d = loads(row["payload_json"], {})
            a = StageAssignment(
                assignment_id=d["assignment_id"],
                project_id=d.get("project_id", ""),
                stage_id=d.get("stage_id", ""),
                resource_type=d.get("resource_type", ""),
                resource_id=d.get("resource_id", ""),
                resource_name=d.get("resource_name", ""),
                status=AssignmentStatus(d.get("status", AssignmentStatus.ACTIVE.value)),
                conflict_warning=d.get("conflict_warning"),
                created_at=_parse_dt(d.get("created_at")) or datetime.now(),
                updated_at=_parse_dt(d.get("updated_at")) or datetime.now(),
            )
            repo._assignments[a.assignment_id] = a
