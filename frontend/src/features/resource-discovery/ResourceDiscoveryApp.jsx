/**
 * ILLAM Frontend - Resource Discovery Foundation
 * features/resource-discovery/ResourceDiscoveryApp.jsx
 *
 * *** VERIFIED (Day 10) *** - genuinely compiled with esbuild, bundled with
 * its real dependencies, and rendered in a headless Chromium browser via
 * Playwright with a mocked fetch layer. Confirmed working at runtime:
 * search, sort (real sort_by/sort_descending params sent), debounced
 * free-text search (real q= param sent), category tab switching, resource
 * detail navigation, and the mobile filter drawer (hidden by default at
 * 375px, opens on toggle). Not tested: a real backend response (only a
 * hand-written fixture), and no automated test suite covers this file
 * (the smoke-test scripts were ad hoc, not committed to the repo).

 * Day 10 Task 2: "Create or extend the main client-side resource
 * discovery page... The page should allow the client to select:
 * Materials / Engineers / Labour / Contractors."
 *
 * This is the single mount point a real ILLAM app shell (Day 8 Section
 * 5's global app structure) would route "/resources" to. It does NOT
 * depend on react-router (npm is unreachable in this sandbox to install
 * it) - it uses simple component state to switch between the category
 * tabs and the list/detail views. This is intentionally a thin,
 * swappable shell: dropping in react-router later means replacing this
 * file's internal state with route params, without touching
 * DiscoveryPage.jsx, ResourceDetailPage.jsx, or any other component.
 *
 * NOTE ON "Contractors": the Day 6-9 data model does not have a
 * separate "Contractor" resource type distinct from Labour Team /
 * Labour Head (Day 3/4's persona and Day 6's schema both model
 * "Contractor" as effectively the same role as "Labour Head" managing
 * a team). Rather than inventing a fourth, undefined resource type with
 * no backend behind it, the "Contractors" tab is mapped onto the
 * existing Labour Team search. Flagged explicitly in the Day 10 report
 * as a decision worth founder confirmation, not silently assumed.
 */

import React, { useState } from "react";
import { DiscoveryPage } from "../pages/DiscoveryPage";
import { ResourceDetailPage } from "../pages/ResourceDetailPage";
import { suppliersApi, engineersApi, labourTeamsApi, materialsApi } from "./api/resourcesApi";
import "./resource-discovery.css";

const CATEGORIES = [
  { key: "supplier", label: "Materials", api: suppliersApi },
  { key: "engineer", label: "Engineers", api: engineersApi },
  { key: "labour_team", label: "Labour / Workforce", api: labourTeamsApi },
  { key: "labour_team_contractor", label: "Contractors", api: labourTeamsApi }, // see note above
];

/**
 * @param {object} [project] - active ILLAM project, passed through to
 *   DiscoveryPage for Task 12 context pre-fill. Optional - the page
 *   works fine with no active project (project === undefined).
 */
export function ResourceDiscoveryApp({ project }) {
  const [activeCategory, setActiveCategory] = useState("supplier");
  const [view, setView] = useState({ mode: "list" }); // { mode: "list" } | { mode: "detail", resourceId }

  const category = CATEGORIES.find((c) => c.key === activeCategory) || CATEGORIES[0];
  // "Contractors" tab reuses the labour_team resourceType/api for search,
  // but keeps its own tab key so the active-tab highlight is correct.
  const resourceType = activeCategory === "labour_team_contractor" ? "labour_team" : activeCategory;

  function handleSelectCategory(key) {
    setActiveCategory(key);
    setView({ mode: "list" });
  }

  function handleOpenDetail(resourceId) {
    setView({ mode: "detail", resourceId });
  }

  function handleRequest(resourceId, createdRequest) {
    // Day 11: RequestForm now submits directly to requestsApi and calls
    // this only after a real request was created - this hook is left for
    // any parent-level side effect (e.g. showing a toast, refreshing a
    // project's request list), not for the submission itself.
    // eslint-disable-next-line no-console
    console.log(`[ILLAM] Request created for ${resourceType} ${resourceId}:`, createdRequest);
  }

  return (
    <div className="illam-resource-discovery-app">
      {!project && (
        // Day 13 Task 7/8: makes the missing-project-context state visible
        // up front, rather than only surfacing it as a submit-time error
        // deep in the Request form. Does not block browsing/comparing -
        // only requesting requires a project (enforced in RequestForm).
        <div className="illam-alert illam-alert--warning" role="status">
          No active project selected — you can browse and compare, but you'll need
          to select a project before sending a request.
        </div>
      )}

      <nav className="illam-category-tabs" role="tablist" aria-label="Resource category">
        {CATEGORIES.map((c) => (
          <button
            key={c.key}
            role="tab"
            aria-selected={activeCategory === c.key}
            className={`illam-button ${activeCategory === c.key ? "illam-button--primary" : "illam-button--secondary"}`}
            onClick={() => handleSelectCategory(c.key)}
          >
            {c.label}
          </button>
        ))}
      </nav>

      {view.mode === "list" ? (
        // DAY 13 BUGFIX: `key={activeCategory}` forces a remount on
        // category switch. Without it, React reused the same DiscoveryPage
        // instance across tabs, so filters/search/sort/comparison-selection
        // state from "Materials" silently leaked into "Engineers" - a real,
        // found-by-inspection bug, not hypothetical.
        <DiscoveryPage
          key={activeCategory}
          resourceType={resourceType}
          api={category.api}
          materialsApi={resourceType === "supplier" ? materialsApi : undefined}
          project={project}
          onOpenDetail={handleOpenDetail}
          onRequest={handleRequest}
        />
      ) : (
        <ResourceDetailPage
          resourceType={resourceType}
          resourceId={view.resourceId}
          api={category.api}
          projectId={project?.id}
          onBack={() => setView({ mode: "list" })}
          onRequest={handleRequest}
        />
      )}
    </div>
  );
}
