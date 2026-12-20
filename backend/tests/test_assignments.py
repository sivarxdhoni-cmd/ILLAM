"""tests/test_assignments.py - Day 16"""

import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.projects.models import AssignmentStatus, Dimensions, Project, ProjectType
from app.projects.repository import (
    AssignmentConflictError,
    AuthorizationError,
    NotFoundError,
    ProjectRepository,
    ValidationError,
)


def make_valid_project(**overrides):
    defaults = dict(
        name="Test House", project_type=ProjectType.NEW_CONSTRUCTION, location="Chennai",
        dimensions=Dimensions(plot_length_ft=40, plot_width_ft=30, floors=2),
        bedrooms=3, budget=2500000, timeline_months=12,
    )
    defaults.update(overrides)
    return Project(**defaults)


class TestAssignments(unittest.TestCase):
    def setUp(self):
        self.repo = ProjectRepository()
        self.project = self.repo.create_project(make_valid_project(), acting_user_id="cust-1")
        self.stages = self.repo.list_stages_for_project(self.project.project_id)

    def test_assign_engineer(self):
        a = self.repo.create_assignment(
            self.stages[0].stage_id, "engineer", "eng-1", "Priya Raman", False, "cust-1"
        )
        self.assertEqual(a.status, AssignmentStatus.ACTIVE)
        self.assertEqual(a.resource_type, "engineer")

    def test_assign_labour_team(self):
        a = self.repo.create_assignment(
            self.stages[1].stage_id, "labour_team", "team-1", "Mason Team A", False, "cust-1"
        )
        self.assertEqual(a.resource_type, "labour_team")

    def test_retrieve_assignments_for_stage(self):
        self.repo.create_assignment(self.stages[0].stage_id, "engineer", "eng-1", "Priya", False, "cust-1")
        result = self.repo.list_assignments_for_stage(self.stages[0].stage_id)
        self.assertEqual(len(result), 1)

    def test_retrieve_assignments_for_project(self):
        self.repo.create_assignment(self.stages[0].stage_id, "engineer", "eng-1", "Priya", False, "cust-1")
        self.repo.create_assignment(self.stages[1].stage_id, "labour_team", "team-1", "Team A", False, "cust-1")
        result = self.repo.list_assignments_for_project(self.project.project_id)
        self.assertEqual(len(result), 2)

    def test_remove_assignment(self):
        a = self.repo.create_assignment(self.stages[0].stage_id, "engineer", "eng-1", "Priya", False, "cust-1")
        removed = self.repo.remove_assignment(a.assignment_id, "cust-1")
        self.assertEqual(removed.status, AssignmentStatus.REMOVED)
        self.assertEqual(len(self.repo.list_assignments_for_stage(self.stages[0].stage_id)), 0)

    def test_change_assignment_is_remove_then_create(self):
        a = self.repo.create_assignment(self.stages[0].stage_id, "engineer", "eng-1", "Priya", False, "cust-1")
        self.repo.remove_assignment(a.assignment_id, "cust-1")
        b = self.repo.create_assignment(self.stages[0].stage_id, "engineer", "eng-2", "Kumar", False, "cust-1")
        active = self.repo.list_assignments_for_stage(self.stages[0].stage_id)
        self.assertEqual(len(active), 1)
        self.assertEqual(active[0].resource_id, "eng-2")

    def test_invalid_stage_raises_not_found(self):
        with self.assertRaises(NotFoundError):
            self.repo.create_assignment("nope", "engineer", "eng-1", "Priya", False, "cust-1")

    def test_duplicate_active_assignment_rejected(self):
        self.repo.create_assignment(self.stages[0].stage_id, "engineer", "eng-1", "Priya", False, "cust-1")
        with self.assertRaises(ValidationError):
            self.repo.create_assignment(self.stages[0].stage_id, "engineer", "eng-1", "Priya", False, "cust-1")

    def test_unavailable_resource_rejected(self):
        with self.assertRaises(AssignmentConflictError):
            self.repo.create_assignment(self.stages[0].stage_id, "engineer", "eng-1", "Priya", True, "cust-1")

    def test_overlapping_schedule_conflict_rejected(self):
        # Clear the sequential dependency between these two stages so this
        # test isolates the resource-overlap conflict, not Day 15's
        # dependency-ordering rule (which would otherwise also legitimately
        # reject this data).
        self.stages[1].depends_on_stage_ids = []
        self.repo.update_stage_schedule(
            self.stages[0].stage_id, {"planned_start": date(2026, 6, 1), "planned_end": date(2026, 6, 15)}, "cust-1"
        )
        self.repo.update_stage_schedule(
            self.stages[1].stage_id, {"planned_start": date(2026, 6, 10), "planned_end": date(2026, 6, 20)}, "cust-1"
        )
        self.repo.create_assignment(self.stages[0].stage_id, "engineer", "eng-1", "Priya", False, "cust-1")
        with self.assertRaises(AssignmentConflictError):
            self.repo.create_assignment(self.stages[1].stage_id, "engineer", "eng-1", "Priya", False, "cust-1")

    def test_non_overlapping_schedule_allowed(self):
        self.stages[1].depends_on_stage_ids = []
        self.repo.update_stage_schedule(
            self.stages[0].stage_id, {"planned_start": date(2026, 6, 1), "planned_end": date(2026, 6, 10)}, "cust-1"
        )
        self.repo.update_stage_schedule(
            self.stages[1].stage_id, {"planned_start": date(2026, 6, 11), "planned_end": date(2026, 6, 20)}, "cust-1"
        )
        self.repo.create_assignment(self.stages[0].stage_id, "engineer", "eng-1", "Priya", False, "cust-1")
        a = self.repo.create_assignment(self.stages[1].stage_id, "engineer", "eng-1", "Priya", False, "cust-1")
        self.assertEqual(a.status, AssignmentStatus.ACTIVE)

    def test_non_owner_cannot_assign(self):
        with self.assertRaises(AuthorizationError):
            self.repo.create_assignment(self.stages[0].stage_id, "engineer", "eng-1", "Priya", False, "someone-else")

    def test_non_owner_cannot_remove(self):
        a = self.repo.create_assignment(self.stages[0].stage_id, "engineer", "eng-1", "Priya", False, "cust-1")
        with self.assertRaises(AuthorizationError):
            self.repo.remove_assignment(a.assignment_id, "someone-else")


if __name__ == "__main__":
    unittest.main(verbosity=2)
