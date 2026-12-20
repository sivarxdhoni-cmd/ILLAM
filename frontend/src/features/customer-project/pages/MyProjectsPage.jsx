/**
 * ILLAM Frontend - features/customer-project/pages/MyProjectsPage.jsx
 * Day 15 Task 1: "My Projects" view - reuses the existing Day 14
 * projectsApi.list()/get() endpoints, no parallel project system.
 */

import React, { useEffect, useState } from "react";
import { projectsApi } from "../api/projectsApi";

export function MyProjectsPage({ onOpenProject, onCreateNew }) {
  const [projects, setProjects] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    projectsApi
      .list()
      .then(setProjects)
      .catch((err) => setError(err.message));
  }, []);

  if (error) {
    return <div className="illam-alert illam-alert--error">Could not load projects — {error}</div>;
  }
  if (projects === null) {
    return <div className="illam-skeleton-card" aria-hidden="true" />;
  }

  return (
    <div className="illam-my-projects">
      <header className="illam-page-header">
        <h1>My Projects</h1>
        <button type="button" className="illam-button illam-button--primary" onClick={onCreateNew}>
          + New Project
        </button>
      </header>

      {projects.length === 0 ? (
        <p className="illam-empty-state">
          No projects yet. Create your first project to get started.
        </p>
      ) : (
        <div className="illam-my-projects-grid">
          {projects.map((project) => (
            <div
              key={project.project_id}
              className="illam-card illam-project-card"
              onClick={() => onOpenProject(project)}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => e.key === "Enter" && onOpenProject(project)}
            >
              <h3>{project.name}</h3>
              <p className="illam-text-secondary">{project.location}</p>
              <dl className="illam-detail-list">
                <dt>Budget</dt><dd>₹{project.budget?.toLocaleString() ?? "—"}</dd>
                <dt>Timeline</dt><dd>{project.timeline_months ? `${project.timeline_months} months` : "—"}</dd>
                <dt>Status</dt><dd>{project.status}</dd>
              </dl>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
