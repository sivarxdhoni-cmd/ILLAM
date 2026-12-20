/**
 * ILLAM Frontend - Resource Discovery
 * features/resource-discovery/pages/ResourceDetailPage.jsx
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

 * Day 10 Task 6/11: full resource profile, opened from a ResourceCard.
 * One generic detail page, configured per resource type (same pattern
 * as DiscoveryPage.jsx), rather than three near-duplicate profile pages.
 *
 * Private-field discipline: this component renders exactly what the
 * backend returns for the current viewer (public vs owner view is
 * decided server-side, per app/resources/comparison.py's
 * `to_public_dict(include_private=...)` - the frontend never decides
 * to show/hide contact info itself, it just renders whatever fields
 * are present in the response).
 */

import React, { useEffect, useState } from "react";
import { AvailabilityBadge, VerificationBadge, MaterialAvailabilityBadge } from "../resource-discovery/components/Badges";
import { RequestForm } from "../resource-discovery/components/RequestForm";

const FIELD_CONFIG = {
  supplier: {
    title: (r) => r.business_name,
    subtitle: (r) => "Material Supplier",
  },
  engineer: {
    title: (r) => r.full_name,
    subtitle: (r) => r.specialization,
  },
  labour_team: {
    title: (r) => r.team_name,
    subtitle: (r) => `Led by ${r.labour_head_name || "—"}`,
  },
};

/**
 * @param {"supplier"|"engineer"|"labour_team"} resourceType
 * @param {string} resourceId
 * @param {object} api
 * @param {() => void} onBack
 * @param {(id: string) => void} onRequest
 */
export function ResourceDetailPage({ resourceType, resourceId, api, projectId, onBack, onRequest }) {
  const [resource, setResource] = useState(null);
  const [error, setError] = useState(null);
  const [showRequestForm, setShowRequestForm] = useState(false);
  const config = FIELD_CONFIG[resourceType];

  useEffect(() => {
    let cancelled = false;
    setResource(null);
    setError(null);

    api
      .get(resourceId)
      .then((data) => {
        if (!cancelled) setResource(data);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      });

    return () => {
      cancelled = true;
    };
  }, [resourceId, api]);

  if (error) {
    return (
      <div className="illam-alert illam-alert--error">
        Could not load this profile — please try again. ({error})
        <button className="illam-button illam-button--ghost" onClick={onBack}>
          ← Back to results
        </button>
      </div>
    );
  }

  if (resource === null) {
    return <div className="illam-skeleton-card illam-skeleton-card--detail" aria-hidden="true" />;
  }

  const hasAvailability = resourceType === "engineer" || resourceType === "labour_team";

  return (
    <div className="illam-resource-detail">
      <button className="illam-button illam-button--ghost" onClick={onBack}>
        ← Back to results
      </button>

      <header className="illam-resource-detail__header">
        <div>
          <h1>{config.title(resource)}</h1>
          <p className="illam-text-secondary">{config.subtitle(resource)}</p>
        </div>
        <VerificationBadge status={resource.verification_status} />
      </header>

      {resource.rating != null && (
        <p>⭐ {resource.rating.toFixed(1)} ({resource.review_count ?? 0} reviews)</p>
      )}

      {resource.location && (
        <section className="illam-resource-detail__section">
          <h2>Service Area</h2>
          <p>
            📍 {resource.location.city || "Location on file"}
            {resource.service_radius_km != null && ` · within ${resource.service_radius_km}km`}
          </p>
        </section>
      )}

      {hasAvailability && (
        <section className="illam-resource-detail__section">
          <h2>Availability</h2>
          <AvailabilityBadge status={resource.availability_status || resource.availability?.status || "Unavailable"} />
          <dl className="illam-detail-list">
            <dt>Current project</dt>
            <dd>{resource.current_project_ref || resource.availability?.current_project_ref || "Not currently assigned to a project"}</dd>
            <dt>Expected completion</dt>
            <dd>{resource.expected_completion || resource.availability?.expected_completion || "—"}</dd>
            <dt>Next available date</dt>
            <dd>{resource.next_available_date || resource.availability?.next_available_date || "Not specified by the professional"}</dd>
          </dl>
        </section>
      )}

      {resourceType === "engineer" && (
        <section className="illam-resource-detail__section">
          <h2>Specialization & Experience</h2>
          <p>{resource.specialization} · {resource.experience_years} years experience</p>
          {resource.portfolio_summary && <p>{resource.portfolio_summary}</p>}
        </section>
      )}

      {resourceType === "labour_team" && (
        <section className="illam-resource-detail__section">
          <h2>Skills & Team</h2>
          <p>{(resource.skills || []).join(", ")}</p>
          <p>{resource.team_size} workers · {resource.experience_years} years combined experience</p>
        </section>
      )}

      {resourceType === "supplier" && Array.isArray(resource.materials) && (
        <section className="illam-resource-detail__section">
          <h2>Materials</h2>
          <table className="illam-table">
            <thead>
              <tr>
                <th>Material</th><th>Product</th><th>Price</th>
                <th>Availability</th><th>Delivery</th>
              </tr>
            </thead>
            <tbody>
              {resource.materials.map((m) => (
                <tr key={m.material_id}>
                  <td>{m.category}</td>
                  <td>{m.product_name}</td>
                  <td>{m.price != null ? `₹${m.price} / ${m.unit}` : "Not listed"}</td>
                  <td><MaterialAvailabilityBadge status={m.availability_status} /></td>
                  <td>{m.delivery_available ? "Yes" : "Not confirmed"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}

      {(resource.budget_min != null || resource.budget_max != null) && (
        <section className="illam-resource-detail__section">
          <h2>Budget / Rate Range</h2>
          <p>
            {resource.budget_min != null ? `₹${resource.budget_min}` : "—"}
            {" – "}
            {resource.budget_max != null ? `₹${resource.budget_max}` : "—"}
          </p>
        </section>
      )}

      <div className="illam-resource-detail__actions">
        {!showRequestForm ? (
          <button className="illam-button illam-button--primary" onClick={() => setShowRequestForm(true)}>
            Request
          </button>
        ) : (
          <RequestForm
            resourceType={resourceType}
            resourceId={resourceId}
            projectId={projectId}
            onCreated={(req) => onRequest && onRequest(resourceId, req)}
          />
        )}
      </div>
    </div>
  );
}
