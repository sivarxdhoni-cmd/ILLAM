"""
tests/test_projects.py - Day 14

Covers: project creation, validation, retrieval, stage auto-creation,
stage status transitions, invalid project data.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.projects.models import (
    ConstructionStage,
    DEFAULT_STAGE_TEMPLATE,
    Dimensions,
    Project,
    ProjectStatus,
    ProjectType,
    StageStatus,
)
from app.projects.repository import (
    AuthorizationError,
    NotFoundError,
    ProjectRepository,
    ValidationError,
)


def make_valid_project(**overrides):
    defaults = dict(
        name="Ramesh's New House",
        project_type=ProjectType.NEW_CONSTRUCTION,
        location="Chennai",
        dimensions=Dimensions(plot_length_ft=40, plot_width_ft=30, floors=2),
        bedrooms=3,
        budget=2500000,
        timeline_months=12,
    )
    defaults.update(overrides)
    return Project(**defaults)


class TestProjectCreation(unittest.TestCase):
    def setUp(self):
        self.repo = ProjectRepository()

    def test_create_project_success(self):
        p = self.repo.create_project(make_valid_project(), acting_user_id="cust-1")
        self.assertEqual(p.owner_user_id, "cust-1")
        self.assertEqual(p.status, ProjectStatus.PLANNING)

    def test_create_project_auto_generates_stages_from_template(self):
        p = self.repo.create_project(make_valid_project(), acting_user_id="cust-1")
        stages = self.repo.list_stages_for_project(p.project_id)
        self.assertEqual(len(stages), len(DEFAULT_STAGE_TEMPLATE))
        self.assertEqual([s.name for s in stages], DEFAULT_STAGE_TEMPLATE)
        self.assertTrue(all(s.status == StageStatus.NOT_STARTED for s in stages))

    def test_stages_are_sequence_ordered(self):
        p = self.repo.create_project(make_valid_project(), acting_user_id="cust-1")
        stages = self.repo.list_stages_for_project(p.project_id)
        self.assertEqual([s.sequence_order for s in stages], list(range(len(DEFAULT_STAGE_TEMPLATE))))


class TestProjectValidation(unittest.TestCase):
    def setUp(self):
        self.repo = ProjectRepository()

    def test_missing_name_rejected(self):
        with self.assertRaises(ValidationError):
            self.repo.create_project(make_valid_project(name=""), acting_user_id="cust-1")

    def test_missing_location_rejected(self):
        with self.assertRaises(ValidationError):
            self.repo.create_project(make_valid_project(location="  "), acting_user_id="cust-1")

    def test_zero_budget_rejected(self):
        with self.assertRaises(ValidationError):
            self.repo.create_project(make_valid_project(budget=0), acting_user_id="cust-1")

    def test_negative_budget_rejected(self):
        with self.assertRaises(ValidationError):
            self.repo.create_project(make_valid_project(budget=-500), acting_user_id="cust-1")

    def test_missing_budget_rejected(self):
        with self.assertRaises(ValidationError):
            self.repo.create_project(make_valid_project(budget=None), acting_user_id="cust-1")

    def test_zero_floors_rejected(self):
        with self.assertRaises(ValidationError):
            self.repo.create_project(
                make_valid_project(dimensions=Dimensions(floors=0)), acting_user_id="cust-1"
            )

    def test_negative_bedrooms_rejected(self):
        with self.assertRaises(ValidationError):
            self.repo.create_project(make_valid_project(bedrooms=-1), acting_user_id="cust-1")

    def test_negative_timeline_rejected(self):
        with self.assertRaises(ValidationError):
            self.repo.create_project(make_valid_project(timeline_months=-3), acting_user_id="cust-1")

    def test_invalid_project_never_creates_stages(self):
        """A rejected project must not leave orphaned stage records behind."""
        try:
            self.repo.create_project(make_valid_project(name=""), acting_user_id="cust-1")
        except ValidationError:
            pass
        self.assertEqual(len(self.repo._stages), 0)


class TestProjectRetrieval(unittest.TestCase):
    def setUp(self):
        self.repo = ProjectRepository()

    def test_get_nonexistent_project_raises(self):
        with self.assertRaises(NotFoundError):
            self.repo.get_project("nope")

    def test_list_projects_for_owner(self):
        self.repo.create_project(make_valid_project(name="House A"), acting_user_id="cust-1")
        self.repo.create_project(make_valid_project(name="House B"), acting_user_id="cust-1")
        self.repo.create_project(make_valid_project(name="House C"), acting_user_id="cust-2")

        cust1_projects = self.repo.list_projects_for_owner("cust-1")
        self.assertEqual(len(cust1_projects), 2)
        cust2_projects = self.repo.list_projects_for_owner("cust-2")
        self.assertEqual(len(cust2_projects), 1)

    def test_update_project_requires_ownership(self):
        p = self.repo.create_project(make_valid_project(), acting_user_id="cust-1")
        with self.assertRaises(AuthorizationError):
            self.repo.update_project(p.project_id, {"name": "Hacked"}, acting_user_id="cust-2")

    def test_update_project_success(self):
        p = self.repo.create_project(make_valid_project(), acting_user_id="cust-1")
        updated = self.repo.update_project(p.project_id, {"budget": 3000000}, acting_user_id="cust-1")
        self.assertEqual(updated.budget, 3000000)

    def test_update_project_still_validates(self):
        p = self.repo.create_project(make_valid_project(), acting_user_id="cust-1")
        with self.assertRaises(ValidationError):
            self.repo.update_project(p.project_id, {"budget": -1}, acting_user_id="cust-1")


class TestStageStatus(unittest.TestCase):
    def setUp(self):
        self.repo = ProjectRepository()
        self.project = self.repo.create_project(make_valid_project(), acting_user_id="cust-1")
        self.stages = self.repo.list_stages_for_project(self.project.project_id)
        self.first_stage = self.stages[0]

    def test_get_stage(self):
        s = self.repo.get_stage(self.first_stage.stage_id)
        self.assertEqual(s.name, DEFAULT_STAGE_TEMPLATE[0])

    def test_get_nonexistent_stage_raises(self):
        with self.assertRaises(NotFoundError):
            self.repo.get_stage("nope")

    def test_valid_transition_not_started_to_in_progress(self):
        updated = self.repo.update_stage_status(
            self.first_stage.stage_id, StageStatus.IN_PROGRESS, acting_user_id="cust-1"
        )
        self.assertEqual(updated.status, StageStatus.IN_PROGRESS)

    def test_valid_transition_in_progress_to_complete(self):
        self.repo.update_stage_status(self.first_stage.stage_id, StageStatus.IN_PROGRESS, "cust-1")
        updated = self.repo.update_stage_status(self.first_stage.stage_id, StageStatus.COMPLETE, "cust-1")
        self.assertEqual(updated.status, StageStatus.COMPLETE)

    def test_invalid_transition_not_started_to_complete_raises(self):
        with self.assertRaises(ValidationError):
            self.repo.update_stage_status(self.first_stage.stage_id, StageStatus.COMPLETE, "cust-1")

    def test_complete_is_terminal(self):
        self.repo.update_stage_status(self.first_stage.stage_id, StageStatus.IN_PROGRESS, "cust-1")
        self.repo.update_stage_status(self.first_stage.stage_id, StageStatus.COMPLETE, "cust-1")
        with self.assertRaises(ValidationError):
            self.repo.update_stage_status(self.first_stage.stage_id, StageStatus.IN_PROGRESS, "cust-1")

    def test_only_owner_can_update_stage_status(self):
        with self.assertRaises(AuthorizationError):
            self.repo.update_stage_status(self.first_stage.stage_id, StageStatus.IN_PROGRESS, "cust-2")

    def test_get_current_stage_returns_first_incomplete(self):
        current = self.repo.get_current_stage(self.project.project_id)
        self.assertEqual(current.name, DEFAULT_STAGE_TEMPLATE[0])

    def test_get_current_stage_advances_after_completion(self):
        self.repo.update_stage_status(self.first_stage.stage_id, StageStatus.IN_PROGRESS, "cust-1")
        self.repo.update_stage_status(self.first_stage.stage_id, StageStatus.COMPLETE, "cust-1")
        current = self.repo.get_current_stage(self.project.project_id)
        self.assertEqual(current.name, DEFAULT_STAGE_TEMPLATE[1])

    def test_get_current_stage_for_all_complete_returns_last(self):
        for s in self.stages:
            self.repo.update_stage_status(s.stage_id, StageStatus.IN_PROGRESS, "cust-1")
            self.repo.update_stage_status(s.stage_id, StageStatus.COMPLETE, "cust-1")
        current = self.repo.get_current_stage(self.project.project_id)
        self.assertEqual(current.name, DEFAULT_STAGE_TEMPLATE[-1])


class TestDay15AuditFixes(unittest.TestCase):
    def setUp(self):
        self.repo = ProjectRepository()
        self.project = self.repo.create_project(make_valid_project(), acting_user_id="cust-1")
        self.stages = self.repo.list_stages_for_project(self.project.project_id)

    def test_default_stages_are_sequentially_chained(self):
        self.assertEqual(self.stages[0].depends_on_stage_ids, [])
        for i in range(1, len(self.stages)):
            self.assertEqual(self.stages[i].depends_on_stage_ids, [self.stages[i - 1].stage_id])

    def test_explicit_null_clears_a_previously_set_date(self):
        from datetime import date
        self.repo.update_stage_schedule(self.stages[0].stage_id, {"planned_end": date(2026, 9, 10)}, "cust-1")
        self.assertIsNotNone(self.repo.get_stage(self.stages[0].stage_id).planned_end)
        self.repo.update_stage_schedule(self.stages[0].stage_id, {"planned_end": None}, "cust-1")
        self.assertIsNone(self.repo.get_stage(self.stages[0].stage_id).planned_end)


if __name__ == "__main__":
    unittest.main(verbosity=2)
