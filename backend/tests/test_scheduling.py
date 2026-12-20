"""
tests/test_scheduling.py - Day 15

Covers Task 4 (scheduling logic) and Task 9 (schedule retrieval, date
update, invalid ranges, dependency validation, delayed-stage detection,
timeline calc, progress calc, project switching, invalid project IDs).
"""

import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.projects.models import ConstructionStage, Dimensions, Project, ProjectType, StageStatus
from app.projects.repository import AuthorizationError, NotFoundError, ProjectRepository, ValidationError
from app.projects.scheduling import (
    ScheduleValidationError,
    calculate_duration_days,
    calculate_project_timeline,
    calculate_schedule_progress,
    is_delayed,
    validate_date_range,
    validate_dependency_start,
)


def make_valid_project(**overrides):
    defaults = dict(
        name="Test House", project_type=ProjectType.NEW_CONSTRUCTION, location="Chennai",
        dimensions=Dimensions(plot_length_ft=40, plot_width_ft=30, floors=2),
        bedrooms=3, budget=2500000, timeline_months=12,
    )
    defaults.update(overrides)
    return Project(**defaults)


class TestDateRangeValidation(unittest.TestCase):
    def test_end_before_start_raises(self):
        with self.assertRaises(ScheduleValidationError):
            validate_date_range(date(2026, 9, 10), date(2026, 9, 1))

    def test_end_equal_start_is_valid(self):
        validate_date_range(date(2026, 9, 1), date(2026, 9, 1))  # should not raise

    def test_end_after_start_is_valid(self):
        validate_date_range(date(2026, 9, 1), date(2026, 9, 10))  # should not raise

    def test_none_dates_do_not_raise(self):
        validate_date_range(None, None)
        validate_date_range(date(2026, 9, 1), None)
        validate_date_range(None, date(2026, 9, 1))


class TestDurationCalculation(unittest.TestCase):
    def test_duration_computed_correctly(self):
        self.assertEqual(calculate_duration_days(date(2026, 9, 1), date(2026, 9, 11)), 10)

    def test_duration_none_when_dates_missing(self):
        self.assertIsNone(calculate_duration_days(None, date(2026, 9, 11)))
        self.assertIsNone(calculate_duration_days(date(2026, 9, 1), None))
        self.assertIsNone(calculate_duration_days(None, None))


class TestDependencyValidation(unittest.TestCase):
    def setUp(self):
        self.predecessor = ConstructionStage(
            stage_id="s1", name="Foundation", sequence_order=0,
            planned_end=date(2026, 9, 10),
        )
        self.dependent = ConstructionStage(
            stage_id="s2", name="Structural Work", sequence_order=1,
            depends_on_stage_ids=["s1"],
        )
        self.all_stages = [self.predecessor, self.dependent]

    def test_start_before_predecessor_end_raises(self):
        with self.assertRaises(ScheduleValidationError):
            validate_dependency_start(self.dependent, self.all_stages, date(2026, 9, 5))

    def test_start_on_or_after_predecessor_end_is_valid(self):
        validate_dependency_start(self.dependent, self.all_stages, date(2026, 9, 10))
        validate_dependency_start(self.dependent, self.all_stages, date(2026, 9, 15))

    def test_completed_predecessor_allows_any_start(self):
        self.predecessor.status = StageStatus.COMPLETE
        validate_dependency_start(self.dependent, self.all_stages, date(2026, 1, 1))

    def test_predecessor_with_no_planned_end_raises(self):
        self.predecessor.planned_end = None
        with self.assertRaises(ScheduleValidationError):
            validate_dependency_start(self.dependent, self.all_stages, date(2026, 9, 5))

    def test_no_dependencies_never_raises(self):
        independent = ConstructionStage(stage_id="s3", name="Independent", sequence_order=0)
        validate_dependency_start(independent, self.all_stages, date(2020, 1, 1))

    def test_no_proposed_start_never_raises(self):
        validate_dependency_start(self.dependent, self.all_stages, None)


class TestDelayDetection(unittest.TestCase):
    def test_explicitly_delayed_status_is_delayed(self):
        stage = ConstructionStage(status=StageStatus.DELAYED)
        self.assertTrue(is_delayed(stage, date(2026, 1, 1)))

    def test_complete_stage_never_delayed_even_if_past_planned_end(self):
        stage = ConstructionStage(status=StageStatus.COMPLETE, planned_end=date(2026, 1, 1))
        self.assertFalse(is_delayed(stage, date(2026, 6, 1)))

    def test_past_planned_end_and_not_complete_is_auto_detected_delayed(self):
        stage = ConstructionStage(status=StageStatus.IN_PROGRESS, planned_end=date(2026, 1, 1))
        self.assertTrue(is_delayed(stage, date(2026, 6, 1)))

    def test_future_planned_end_not_delayed(self):
        stage = ConstructionStage(status=StageStatus.IN_PROGRESS, planned_end=date(2026, 12, 1))
        self.assertFalse(is_delayed(stage, date(2026, 6, 1)))

    def test_no_planned_end_not_delayed(self):
        stage = ConstructionStage(status=StageStatus.NOT_STARTED, planned_end=None)
        self.assertFalse(is_delayed(stage, date(2026, 6, 1)))


class TestTimelineCalculation(unittest.TestCase):
    def test_timeline_from_multiple_stages(self):
        stages = [
            ConstructionStage(planned_start=date(2026, 1, 1), planned_end=date(2026, 2, 1)),
            ConstructionStage(planned_start=date(2026, 2, 1), planned_end=date(2026, 4, 1)),
        ]
        timeline = calculate_project_timeline(stages)
        self.assertEqual(timeline["planned_start"], date(2026, 1, 1))
        self.assertEqual(timeline["planned_end"], date(2026, 4, 1))
        self.assertEqual(timeline["duration_days"], (date(2026, 4, 1) - date(2026, 1, 1)).days)

    def test_timeline_none_when_no_dates_set(self):
        stages = [ConstructionStage(), ConstructionStage()]
        timeline = calculate_project_timeline(stages)
        self.assertIsNone(timeline["planned_start"])
        self.assertIsNone(timeline["planned_end"])
        self.assertIsNone(timeline["duration_days"])


class TestScheduleProgress(unittest.TestCase):
    def test_empty_stage_list_returns_zero_not_a_crash(self):
        progress = calculate_schedule_progress([], date(2026, 1, 1))
        self.assertEqual(progress["overall_percentage"], 0)
        self.assertIsNone(progress["current_stage"])

    def test_progress_percentage_and_current_stage(self):
        stages = [
            ConstructionStage(stage_id="s1", status=StageStatus.COMPLETE),
            ConstructionStage(stage_id="s2", status=StageStatus.IN_PROGRESS),
            ConstructionStage(stage_id="s3", status=StageStatus.NOT_STARTED),
            ConstructionStage(stage_id="s4", status=StageStatus.NOT_STARTED),
        ]
        progress = calculate_schedule_progress(stages, date(2026, 1, 1))
        self.assertEqual(progress["overall_percentage"], 25)
        self.assertEqual(progress["current_stage"], "s2")
        self.assertEqual(progress["completed_stages"], ["s1"])

    def test_delayed_stages_detected_in_progress_summary(self):
        stages = [
            ConstructionStage(stage_id="s1", status=StageStatus.IN_PROGRESS, planned_end=date(2026, 1, 1)),
        ]
        progress = calculate_schedule_progress(stages, date(2026, 6, 1))
        self.assertIn("s1", progress["delayed_stages"])


class TestRepositoryScheduling(unittest.TestCase):
    def setUp(self):
        self.repo = ProjectRepository()
        self.project = self.repo.create_project(make_valid_project(), acting_user_id="cust-1")
        self.stages = self.repo.list_stages_for_project(self.project.project_id)

    def test_update_stage_schedule_sets_planned_dates(self):
        stage = self.stages[0]
        updated = self.repo.update_stage_schedule(
            stage.stage_id, {"planned_start": date(2026, 9, 1), "planned_end": date(2026, 9, 10)}, "cust-1"
        )
        self.assertEqual(updated.planned_start, date(2026, 9, 1))
        self.assertEqual(updated.planned_end, date(2026, 9, 10))

    def test_invalid_date_range_rejected_and_stage_unchanged(self):
        stage = self.stages[0]
        original_end = stage.planned_end
        with self.assertRaises(ScheduleValidationError):
            self.repo.update_stage_schedule(
                stage.stage_id, {"planned_start": date(2026, 9, 10), "planned_end": date(2026, 9, 1)}, "cust-1"
            )
        self.assertEqual(self.repo.get_stage(stage.stage_id).planned_end, original_end)

    def test_dependency_violation_rejected(self):
        # Stage 0 (Planning) has no planned_end yet; Stage 1 (Site Prep)
        # depends on it via the default template's chained dependencies -
        # wait, Day 14's default stages don't auto-link dependencies, so
        # set one explicitly for this test.
        self.stages[1].depends_on_stage_ids = [self.stages[0].stage_id]
        with self.assertRaises(ScheduleValidationError):
            self.repo.update_stage_schedule(
                self.stages[1].stage_id, {"planned_start": date(2026, 1, 1)}, "cust-1"
            )

    def test_non_owner_cannot_reschedule(self):
        stage = self.stages[0]
        with self.assertRaises(AuthorizationError):
            self.repo.update_stage_schedule(stage.stage_id, {"planned_start": date(2026, 9, 1)}, "someone-else")

    def test_get_schedule_returns_stages_timeline_progress(self):
        schedule = self.repo.get_schedule(self.project.project_id, reference_date=date(2026, 1, 1))
        self.assertEqual(len(schedule["stages"]), 10)
        self.assertIn("planned_start", schedule["timeline"])
        self.assertIn("overall_percentage", schedule["progress"])

    def test_get_schedule_invalid_project_id_raises_not_found(self):
        with self.assertRaises(NotFoundError):
            self.repo.get_schedule("nonexistent", reference_date=date(2026, 1, 1))

    def test_project_switching_returns_correct_schedule_per_project(self):
        other_project = self.repo.create_project(make_valid_project(name="Other House"), acting_user_id="cust-1")
        schedule_a = self.repo.get_schedule(self.project.project_id, reference_date=date(2026, 1, 1))
        schedule_b = self.repo.get_schedule(other_project.project_id, reference_date=date(2026, 1, 1))
        ids_a = {s.stage_id for s in schedule_a["stages"]}
        ids_b = {s.stage_id for s in schedule_b["stages"]}
        self.assertEqual(len(ids_a & ids_b), 0, "Different projects must never share stage IDs")


if __name__ == "__main__":
    unittest.main(verbosity=2)
