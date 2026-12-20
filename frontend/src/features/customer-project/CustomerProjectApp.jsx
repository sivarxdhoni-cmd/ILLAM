/**
 * ILLAM Frontend - features/customer-project/CustomerProjectApp.jsx
 * Day 14 Task 6: Create Project → Dimensions → Review → Dashboard,
 * plus a real link into ResourceDiscoveryApp with actual project
 * context - this is the "Project selection" mechanism flagged as
 * missing in the Day 13 report, now implemented for real rather than
 * left as a prop nobody ever populates.
 *
 * Same dependency-free, state-based navigation pattern as
 * ResourceDiscoveryApp.jsx (no router library available/installable
 * in this environment - confirmed again, see Day 9-13 notes).
 */

import React, { useState } from "react";
import { ProjectCreationWizard } from "./components/ProjectCreationWizard";
import { ProjectDashboardPage } from "./pages/ProjectDashboardPage";
import { MyProjectsPage } from "./pages/MyProjectsPage";
import { ResourceDiscoveryApp } from "../resource-discovery/ResourceDiscoveryApp";
import "../resource-discovery/resource-discovery.css";
import "./customer-project.css";

export function CustomerProjectApp() {
  const [view, setView] = useState({ mode: "list" });
  // { mode: "list" } | { mode: "create" } | { mode: "dashboard", project } | { mode: "resources", project }

  if (view.mode === "list") {
    return (
      <div className="illam-customer-project-app">
        <MyProjectsPage
          onOpenProject={(project) => setView({ mode: "dashboard", project })}
          onCreateNew={() => setView({ mode: "create" })}
        />
      </div>
    );
  }

  if (view.mode === "create") {
    return (
      <div className="illam-customer-project-app">
        <button type="button" className="illam-button illam-button--ghost" onClick={() => setView({ mode: "list" })}>
          ← Back to My Projects
        </button>
        <ProjectCreationWizard onCreated={(project) => setView({ mode: "dashboard", project })} />
      </div>
    );
  }

  if (view.mode === "resources") {
    // Bridges shape differences between Project (`project_id`, flat
    // `location` string, `budget`) and what ResourceDiscoveryApp/
    // useProjectContext expect (`id`, `budget.max`, `land.location.{lat,lng}`)
    // - found by inspection before this was ever tested. Budget maps
    // cleanly; location does NOT (no geocoding exists anywhere in this
    // app - a known limitation, not silently hidden - so lat/lng
    // pre-fill simply won't happen for a project until a geocoding
    // integration exists).
    const projectForDiscovery = {
      ...view.project,
      id: view.project.project_id,
      budget: { max: view.project.budget },
    };
    return (
      <div className="illam-customer-project-app">
        <button type="button" className="illam-button illam-button--ghost" onClick={() => setView({ mode: "dashboard", project: view.project })}>
          ← Back to Project Dashboard
        </button>
        <ResourceDiscoveryApp project={projectForDiscovery} />
      </div>
    );
  }

  return (
    <div className="illam-customer-project-app">
      <button type="button" className="illam-button illam-button--ghost" onClick={() => setView({ mode: "list" })}>
        ← Back to My Projects
      </button>
      <ProjectDashboardPage
        projectId={view.project.project_id}
        onOpenResourceDiscovery={(project) => setView({ mode: "resources", project })}
      />
    </div>
  );
}
