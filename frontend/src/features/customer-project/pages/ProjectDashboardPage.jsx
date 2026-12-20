/**
 * ILLAM Frontend - features/customer-project/pages/ProjectDashboardPage.jsx
 * Day 14 Task 2/4, DAY 15 REWRITE (Task 5/8): the Day 14 version called
 * a nonexistent `/projects/{id}/dashboard` endpoint and used wrong field
 * names (`target_budget`, flat `floors`/`plot_length`) - found broken by
 * inspection before ever touching Day 15 scope. Rewritten to use the
 * real `projectsApi.get()` + `projectsApi.getSchedule()` endpoints, and
 * extended with the Day 15 Schedule section (Task 5): timeline summary,
 * delayed/upcoming/completed stage breakdown, a simple CSS-bar Gantt-
 * style timeline, and inline planned-date editing with validation.
 */

import React, { useEffect, useState } from "react";
import { projectsApi } from "../api/projectsApi";
import { engineersApi, labourTeamsApi } from "../../resource-discovery/api/resourcesApi";
import { ConstructionStagesList } from "../components/ConstructionStagesList";
import { ScheduleTimeline } from "../components/ScheduleTimeline";

export function ProjectDashboardPage({ projectId, onOpenResourceDiscovery }) {
  const [project, setProject] = useState(null);
  const [schedule, setSchedule] = useState(null);
  const [error, setError] = useState(null);

  async function loadAll() {
    try {
      const [projectData, scheduleData] = await Promise.all([
        projectsApi.get(projectId),
        projectsApi.getSchedule(projectId),
      ]);
      setProject(projectData);
      setSchedule(scheduleData);
      setError(null);
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    setProject(null);
    setSchedule(null);
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectId]);

  async function handleUpdateStatus(stageId, status) {
    try {
      await projectsApi.updateStageStatus(stageId, status);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleReschedule(stageId, updates) {
    try {
      await projectsApi.updateStageSchedule(stageId, updates);
      await loadAll();
      return { ok: true };
    } catch (err) {
      // Task 6: "clearly show validation errors" - returned to the
      // caller (ScheduleTimeline) rather than only set on page-level
      // error state, so the error can render right next to the stage
      // being edited, not just at the top of the page.
      return { ok: false, message: err.message };
    }
  }

  if (error && !project) {
    return <div className="illam-alert illam-alert--error">Could not load project — {error}</div>;
  }
  if (!project || !schedule) {
    return <div className="illam-skeleton-card illam-skeleton-card--detail" aria-hidden="true" />;
  }

  return (
    <div className="illam-project-dashboard">
      <header className="illam-page-header">
        <div>
          <h1>{project.name}</h1>
          <p className="illam-text-secondary">{project.project_type} · {project.location}</p>
        </div>
        <span className="illam-badge illam-badge--neutral">{project.status}</span>
      </header>

      {error && <div className="illam-alert illam-alert--error">{error}</div>}

      <section className="illam-dashboard-grid">
        <div className="illam-card">
          <h2>Project Summary</h2>
          <dl className="illam-detail-list">
            <dt>Budget</dt><dd>₹{project.budget?.toLocaleString() ?? "—"}</dd>
            <dt>Timeline target</dt><dd>{project.timeline_months ? `${project.timeline_months} months` : "Not specified"}</dd>
            <dt>Bedrooms</dt><dd>{project.bedrooms}</dd>
            <dt>Required spaces</dt><dd>{project.required_spaces.join(", ") || "—"}</dd>
          </dl>
        </div>

        <div className="illam-card">
          <h2>Dimensions (Planning Context)</h2>
          <dl className="illam-detail-list">
            <dt>Plot</dt><dd>{project.dimensions.plot_length_ft ?? "—"} x {project.dimensions.plot_width_ft ?? "—"} ft</dd>
            <dt>Built-up</dt><dd>{project.dimensions.built_up_length_ft ?? "—"} x {project.dimensions.built_up_width_ft ?? "—"} ft</dd>
            <dt>Floors</dt><dd>{project.dimensions.floors}</dd>
          </dl>
          <p className="illam-3d-disclaimer">
            These dimensions are planning inputs only. No 3D visualization or
            structural drawing has been generated from them. Any future
            visualization is conceptual and is not a substitute for an
            approved architectural or structural drawing from a licensed
            professional.
          </p>
        </div>

        <div className="illam-card">
          <h2>Progress</h2>
          <p className="illam-progress-percentage">{schedule.progress.overall_percentage}%</p>
          <dl className="illam-detail-list">
            <dt>Completed stages</dt><dd>{schedule.progress.completed_stages.length} of {schedule.stages.length}</dd>
            <dt>Delayed stages</dt><dd>{schedule.progress.delayed_stages.length}</dd>
          </dl>
        </div>
      </section>

      <section>
        <h2>Schedule</h2>
        <ScheduleTimeline
          schedule={schedule} onReschedule={handleReschedule}
          engineersApi={engineersApi} labourTeamsApi={labourTeamsApi} projectsApi={projectsApi}
        />
      </section>

      <section>
        <h2>Construction Stages</h2>
        <ConstructionStagesList
          stages={schedule.stages}
          delayedStageIds={schedule.progress.delayed_stages}
          onUpdateStatus={handleUpdateStatus}
        />
      </section>

      <div className="illam-dashboard-actions">
        <button
          type="button"
          className="illam-button illam-button--primary"
          onClick={() => onOpenResourceDiscovery(project)}
        >
          Find Materials, Engineers & Labour for this Project
        </button>
      </div>
    </div>
  );
}
