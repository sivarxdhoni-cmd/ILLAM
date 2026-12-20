/**
 * ILLAM Frontend - features/customer-project/components/ScheduleTimeline.jsx
 * Day 15 Task 5/6.
 *
 * Renders: timeline summary (total duration, planned start/end),
 * current/delayed/upcoming/completed stage counts, a simple CSS-bar
 * Gantt-style visualization (proportional bars along a shared date
 * axis - not a canvas/SVG library, since none is installed/installable
 * here), and an inline date-editing form per stage with real backend
 * validation surfaced inline (Task 6: "do not silently accept invalid
 * schedules").
 *
 * Scheduling is explicitly presented as planning/coordination only
 * (Task 11) - no stage here implies a structural engineering guarantee;
 * dates are the customer's own planning input, validated only for
 * internal consistency (ranges, dependency ordering), never "approved"
 * by any professional through this UI.
 */

import React, { useEffect, useState } from "react";

function daysBetween(a, b) {
  return Math.round((new Date(b) - new Date(a)) / 86400000);
}

/** Computes each stage's horizontal bar position/width as a percentage
 * of the overall timeline span - a lightweight Gantt substitute using
 * only CSS, since no charting library is available in this environment. */
function computeGanttBars(stages, timelineStart, timelineEnd) {
  // Fix: previously returned [] entirely when no stage had planned
  // dates yet, meaning a brand-new project's Gantt section rendered
  // nothing at all - found via browser testing, not assumed. Now
  // always returns one row per stage; only the bar itself is
  // conditional on having a valid timeline window.
  const hasTimeline = Boolean(timelineStart && timelineEnd);
  const totalDays = hasTimeline ? Math.max(daysBetween(timelineStart, timelineEnd), 1) : 1;

  return stages.map((stage) => {
    if (!hasTimeline || !stage.planned_start || !stage.planned_end) {
      return { stage, leftPct: 0, widthPct: 0, unscheduled: true };
    }
    const offsetDays = daysBetween(timelineStart, stage.planned_start);
    const durationDays = Math.max(daysBetween(stage.planned_start, stage.planned_end), 1);
    return {
      stage,
      leftPct: (offsetDays / totalDays) * 100,
      widthPct: Math.min((durationDays / totalDays) * 100, 100),
      unscheduled: false,
    };
  });
}

function StageRescheduleForm({ stage, onReschedule }) {
  const [plannedStart, setPlannedStart] = useState(stage.planned_start || "");
  const [plannedEnd, setPlannedEnd] = useState(stage.planned_end || "");
  const [error, setError] = useState(null);
  const [saving, setSaving] = useState(false);

  async function handleSave() {
    setSaving(true);
    setError(null);
    const result = await onReschedule(stage.stage_id, {
      planned_start: plannedStart || undefined,
      planned_end: plannedEnd || undefined,
    });
    setSaving(false);
    if (!result.ok) {
      // Task 6: show the real backend validation message, not a generic failure.
      setError(result.message);
    }
  }

  return (
    <div className="illam-reschedule-form">
      <label>
        Planned start
        <input type="date" value={plannedStart} onChange={(e) => setPlannedStart(e.target.value)} />
      </label>
      <label>
        Planned end
        <input type="date" value={plannedEnd} onChange={(e) => setPlannedEnd(e.target.value)} />
      </label>
      <button type="button" className="illam-button illam-button--secondary" onClick={handleSave} disabled={saving}>
        {saving ? "Saving…" : "Update dates"}
      </button>
      {error && <p className="illam-reschedule-error" role="alert">{error}</p>}
    </div>
  );
}

function StageAssignmentPanel({ stage, engineersApi, labourTeamsApi, projectsApi }) {
  const [assignments, setAssignments] = useState(null);
  const [engineerOptions, setEngineerOptions] = useState([]);
  const [labourOptions, setLabourOptions] = useState([]);
  const [error, setError] = useState(null);

  async function load() {
    try {
      const [a, engResult, labResult] = await Promise.all([
        projectsApi.listStageAssignments(stage.stage_id),
        engineersApi.search({}),
        labourTeamsApi.search({}),
      ]);
      setAssignments(a);
      setEngineerOptions(engResult.items || []);
      setLabourOptions(labResult.items || []);
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => { load(); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [stage.stage_id]);

  async function handleAssign(resourceType, resourceId) {
    if (!resourceId) return;
    setError(null);
    try {
      await projectsApi.assignResource(stage.stage_id, resourceType, resourceId);
      await load();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleRemove(assignmentId) {
    try {
      await projectsApi.removeAssignment(assignmentId);
      await load();
    } catch (err) {
      setError(err.message);
    }
  }

  if (!assignments) return null;

  const currentEngineer = assignments.find((a) => a.resource_type === "engineer");
  const currentLabour = assignments.find((a) => a.resource_type === "labour_team");

  return (
    <div className="illam-assignment-panel">
      <h4>Assignments</h4>
      {error && <p className="illam-reschedule-error" role="alert">{error}</p>}

      <div className="illam-assignment-row">
        <span>Engineer:</span>
        {currentEngineer ? (
          <>
            <span className="illam-badge illam-badge--success">{currentEngineer.resource_name}</span>
            <button type="button" className="illam-button illam-button--ghost" onClick={() => handleRemove(currentEngineer.assignment_id)}>Remove</button>
          </>
        ) : (
          <select defaultValue="" onChange={(e) => handleAssign("engineer", e.target.value)}>
            <option value="" disabled>Assign engineer…</option>
            {engineerOptions.map((e) => (
              <option key={e.engineer_id} value={e.engineer_id}>{e.full_name} ({e.availability_status})</option>
            ))}
          </select>
        )}
      </div>

      <div className="illam-assignment-row">
        <span>Labour team:</span>
        {currentLabour ? (
          <>
            <span className="illam-badge illam-badge--success">{currentLabour.resource_name}</span>
            <button type="button" className="illam-button illam-button--ghost" onClick={() => handleRemove(currentLabour.assignment_id)}>Remove</button>
          </>
        ) : (
          <select defaultValue="" onChange={(e) => handleAssign("labour_team", e.target.value)}>
            <option value="" disabled>Assign labour team…</option>
            {labourOptions.map((t) => (
              <option key={t.team_id} value={t.team_id}>{t.team_name} ({t.availability_status})</option>
            ))}
          </select>
        )}
      </div>
    </div>
  );
}

export function ScheduleTimeline({ schedule, onReschedule, engineersApi, labourTeamsApi, projectsApi }) {
  const { stages, timeline, progress } = schedule;
  const [expandedStageId, setExpandedStageId] = useState(null);

  const delayedStages = stages.filter((s) => progress.delayed_stages.includes(s.stage_id));
  const upcomingStages = stages.filter((s) => progress.upcoming_stages.includes(s.stage_id));
  const completedStages = stages.filter((s) => progress.completed_stages.includes(s.stage_id));
  const currentStage = stages.find((s) => s.stage_id === progress.current_stage);

  const ganttBars = computeGanttBars(stages, timeline.planned_start, timeline.planned_end);

  return (
    <div className="illam-schedule-timeline">
      <div className="illam-schedule-summary">
        <div>
          <span className="illam-schedule-summary__label">Total duration</span>
          <span className="illam-schedule-summary__value">
            {timeline.duration_days != null ? `${timeline.duration_days} days` : "Not yet scheduled"}
          </span>
        </div>
        <div>
          <span className="illam-schedule-summary__label">Planned window</span>
          <span className="illam-schedule-summary__value">
            {timeline.planned_start && timeline.planned_end
              ? `${timeline.planned_start} → ${timeline.planned_end}`
              : "Set planned dates on stages to see the overall window"}
          </span>
        </div>
        <div>
          <span className="illam-schedule-summary__label">Current stage</span>
          <span className="illam-schedule-summary__value">{currentStage ? currentStage.name : "Not started"}</span>
        </div>
        <div>
          <span className="illam-schedule-summary__label">Completed / Delayed / Upcoming</span>
          <span className="illam-schedule-summary__value">
            {completedStages.length} / {delayedStages.length} / {upcomingStages.length}
          </span>
        </div>
      </div>

      {delayedStages.length > 0 && (
        <div className="illam-alert illam-alert--warning" role="status">
          {delayedStages.length} stage{delayedStages.length > 1 ? "s are" : " is"} delayed:{" "}
          {delayedStages.map((s) => s.name).join(", ")}
        </div>
      )}

      {/* Gantt-style visualization (Task 5) */}
      <div className="illam-gantt" role="img" aria-label="Construction stage timeline">
        {ganttBars.map(({ stage, leftPct, widthPct, unscheduled }) => (
          <div key={stage.stage_id} className="illam-gantt-row">
            <span className="illam-gantt-row__label">{stage.name}</span>
            <div className="illam-gantt-row__track">
              {unscheduled ? (
                <span className="illam-gantt-row__unscheduled">Not scheduled</span>
              ) : (
                <div
                  className={`illam-gantt-row__bar illam-gantt-row__bar--${stage.status.replace(/\s+/g, "-").toLowerCase()}`}
                  style={{ marginLeft: `${leftPct}%`, width: `${Math.max(widthPct, 2)}%` }}
                  title={`${stage.name}: ${stage.planned_start} → ${stage.planned_end}`}
                />
              )}
            </div>
          </div>
        ))}
      </div>

      {/* Stage schedule list with planned vs actual + dependency info + reschedule (Task 5/6) */}
      <ul className="illam-schedule-stage-list">
        {stages.map((stage) => (
          <li key={stage.stage_id} className="illam-schedule-stage-list__item">
            <button
              type="button"
              className="illam-schedule-stage-list__toggle"
              onClick={() => setExpandedStageId(expandedStageId === stage.stage_id ? null : stage.stage_id)}
            >
              {stage.name} — Planned: {stage.planned_start || "—"} to {stage.planned_end || "—"}
              {stage.actual_start && ` · Actual: ${stage.actual_start} to ${stage.actual_end || "in progress"}`}
              {stage.duration_days != null && ` (${stage.duration_days}d)`}
            </button>
            {stage.depends_on_stage_ids.length > 0 && (
              <p className="illam-text-secondary">
                Depends on: {stage.depends_on_stage_ids
                  .map((id) => stages.find((s) => s.stage_id === id)?.name || id)
                  .join(", ")}
              </p>
            )}
            {expandedStageId === stage.stage_id && (
              <>
                <StageRescheduleForm stage={stage} onReschedule={onReschedule} />
                {engineersApi && labourTeamsApi && projectsApi && (
                  <StageAssignmentPanel
                    stage={stage} engineersApi={engineersApi}
                    labourTeamsApi={labourTeamsApi} projectsApi={projectsApi}
                  />
                )}
              </>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
