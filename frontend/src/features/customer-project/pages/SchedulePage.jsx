/**
 * ILLAM Frontend - features/customer-project/pages/SchedulePage.jsx
 * Day 15 Task 5/6: Scheduling section connected to the Project Dashboard.
 *
 * Consumes GET /projects/{id}/schedule (real backend endpoint, Day 15)
 * and PATCH /stages/{id}/schedule for rescheduling. All numbers/dates
 * shown come directly from that response - nothing here computes or
 * guesses a date/percentage independently of the backend.
 */

import React, { useEffect, useState } from "react";
import { projectsApi } from "../api/projectsApi";

const STATUS_BADGE_CLASS = {
  "Not Started": "illam-badge--neutral",
  "In Progress": "illam-badge--warning",
  Complete: "illam-badge--success",
  Delayed: "illam-badge--error",
};

/** Simple CSS-bar Gantt-style row: a track spanning the project's
 * overall timeline, with a filled segment for this stage's planned
 * start/end. Falls back to a "not scheduled" placeholder rather than
 * drawing a fabricated bar when a stage has no planned dates. */
function GanttRow({ stage, timelineStart, timelineEnd }) {
  if (!stage.planned_start || !stage.planned_end || !timelineStart || !timelineEnd) {
    return (
      <div className="illam-gantt-row">
        <span className="illam-gantt-row__label">{stage.name}</span>
        <span className="illam-gantt-row__unscheduled">Not scheduled yet</span>
      </div>
    );
  }

  const totalMs = new Date(timelineEnd) - new Date(timelineStart);
  const offsetMs = new Date(stage.planned_start) - new Date(timelineStart);
  const widthMs = new Date(stage.planned_end) - new Date(stage.planned_start);
  const offsetPct = totalMs > 0 ? (offsetMs / totalMs) * 100 : 0;
  const widthPct = totalMs > 0 ? Math.max((widthMs / totalMs) * 100, 2) : 100;

  return (
    <div className="illam-gantt-row">
      <span className="illam-gantt-row__label">{stage.name}</span>
      <div className="illam-gantt-track">
        <div
          className={`illam-gantt-bar illam-gantt-bar--${stage.status.replace(/\s+/g, "-").toLowerCase()}`}
          style={{ marginLeft: `${offsetPct}%`, width: `${widthPct}%` }}
          title={`${stage.planned_start} → ${stage.planned_end}`}
        />
      </div>
    </div>
  );
}

function RescheduleForm({ stage, onSave }) {
  const [plannedStart, setPlannedStart] = useState(stage.planned_start || "");
  const [plannedEnd, setPlannedEnd] = useState(stage.planned_end || "");
  const [error, setError] = useState(null);
  const [saving, setSaving] = useState(false);

  async function handleSave() {
    setError(null);
    setSaving(true);
    try {
      await onSave(stage.stage_id, {
        planned_start: plannedStart || undefined,
        planned_end: plannedEnd || undefined,
      });
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="illam-reschedule-form">
      <input type="date" value={plannedStart} onChange={(e) => setPlannedStart(e.target.value)} aria-label={`Planned start for ${stage.name}`} />
      <input type="date" value={plannedEnd} onChange={(e) => setPlannedEnd(e.target.value)} aria-label={`Planned end for ${stage.name}`} />
      <button type="button" className="illam-button illam-button--secondary" onClick={handleSave} disabled={saving}>
        {saving ? "Saving…" : "Save"}
      </button>
      {error && <span className="illam-inline-error">{error}</span>}
    </div>
  );
}

export function SchedulePage({ projectId }) {
  const [schedule, setSchedule] = useState(null);
  const [error, setError] = useState(null);

  async function loadSchedule() {
    try {
      const data = await projectsApi.getSchedule(projectId);
      setSchedule(data);
      setError(null);
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    setSchedule(null);
    loadSchedule();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectId]);

  async function handleReschedule(stageId, updates) {
    // Task 6: do NOT silently accept invalid schedules - a 409 from the
    // backend's dependency/date-range validation propagates as a thrown
    // error, caught and shown inline by RescheduleForm above.
    await projectsApi.updateStageSchedule(stageId, updates);
    await loadSchedule();
  }

  if (error) {
    return <div className="illam-alert illam-alert--error">Could not load schedule — {error}</div>;
  }
  if (!schedule) {
    return <div className="illam-skeleton-card illam-skeleton-card--detail" aria-hidden="true" />;
  }

  const { stages, timeline, progress } = schedule;
  const delayedStages = stages.filter((s) => progress.delayed_stages.includes(s.stage_id));
  const upcomingStages = stages.filter((s) => progress.upcoming_stages.includes(s.stage_id));
  const completedStages = stages.filter((s) => progress.completed_stages.includes(s.stage_id));
  const currentStage = stages.find((s) => s.stage_id === progress.current_stage);

  return (
    <div className="illam-schedule-page">
      <section className="illam-dashboard-grid">
        <div className="illam-card">
          <h2>Project Timeline</h2>
          <dl className="illam-detail-list">
            <dt>Planned start</dt><dd>{timeline.planned_start || "Not scheduled yet"}</dd>
            <dt>Planned end</dt><dd>{timeline.planned_end || "Not scheduled yet"}</dd>
            <dt>Total duration</dt><dd>{timeline.duration_days != null ? `${timeline.duration_days} days` : "—"}</dd>
          </dl>
        </div>
        <div className="illam-card">
          <h2>Progress</h2>
          <p className="illam-progress-percentage">{progress.overall_percentage}%</p>
          <p>Current stage: {currentStage ? currentStage.name : "Not started"}</p>
        </div>
        <div className="illam-card">
          <h2>Status Summary</h2>
          <dl className="illam-detail-list">
            <dt>Completed</dt><dd>{completedStages.length}</dd>
            <dt>Delayed</dt><dd>{delayedStages.length}</dd>
            <dt>Upcoming</dt><dd>{upcomingStages.length}</dd>
          </dl>
        </div>
      </section>

      {delayedStages.length > 0 && (
        <div className="illam-alert illam-alert--error" role="alert">
          Delayed stages: {delayedStages.map((s) => s.name).join(", ")}
        </div>
      )}

      <section>
        <h2>Timeline (Planning View)</h2>
        <p className="illam-text-secondary illam-3d-disclaimer">
          This is a planning/coordination view based on entered dates. It is not
          a guarantee of construction completion and does not represent
          structural engineering analysis.
        </p>
        <div className="illam-gantt-chart">
          {stages.map((stage) => (
            <GanttRow key={stage.stage_id} stage={stage} timelineStart={timeline.planned_start} timelineEnd={timeline.planned_end} />
          ))}
        </div>
      </section>

      <section>
        <h2>Stage Schedule</h2>
        <ol className="illam-stages-list">
          {stages.map((stage) => (
            <li key={stage.stage_id} className="illam-stage-item">
              <div className="illam-stage-item__header">
                <span className="illam-stage-item__name">{stage.sequence_order + 1}. {stage.name}</span>
                <span className={`illam-badge ${STATUS_BADGE_CLASS[stage.status] || "illam-badge--neutral"}`}>
                  {stage.status}
                </span>
              </div>
              <div className="illam-stage-item__meta">
                <span>Planned: {stage.planned_start || "—"} → {stage.planned_end || "—"}</span>
                <span>Actual: {stage.actual_start || "—"} → {stage.actual_end || "—"}</span>
                {stage.duration_days != null && <span>Duration: {stage.duration_days} days</span>}
                {stage.depends_on_stage_ids.length > 0 && <span>Depends on {stage.depends_on_stage_ids.length} stage(s)</span>}
              </div>
              <RescheduleForm stage={stage} onSave={handleReschedule} />
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}
