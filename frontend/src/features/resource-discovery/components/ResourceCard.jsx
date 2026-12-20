/**
 * ILLAM Frontend - Resource Discovery Foundation
 * features/resource-discovery/components/ResourceCard.jsx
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

 * Day 8 UI/UX design system's component contract (Section 36:
 * "exactly one comparison/card component, reused across Engineers /
 * Labour / Materials / Cost Estimates, not four bespoke versions").
 *
 * Task 6/7: ONE reusable card, configured per resource type, instead
 * of separate ResourceCardSupplier / ResourceCardEngineer / etc.
 *
 * Props:
 *   resource: object shaped per Day 6 entity (Supplier | Engineer | LabourTeam)
 *   resourceType: "supplier" | "engineer" | "labour_team"
 *   onOpenDetail: (resourceId) => void
 *   onRequest: (resourceId) => void   // "Request" action (Section 13/17)
 */

import React from "react";
import { VerificationBadge, AvailabilityBadge, MaterialAvailabilityBadge } from "./Badges";

function primaryLabel(resource, resourceType) {
  if (resourceType === "supplier") return resource.business_name;
  if (resourceType === "engineer") return resource.full_name;
  if (resourceType === "labour_team") return resource.team_name;
  return "Unknown resource";
}

function secondaryLabel(resource, resourceType) {
  if (resourceType === "supplier") {
    const categories = (resource.materials || [])
      .map((m) => m.category)
      .filter((v, i, arr) => arr.indexOf(v) === i);
    return categories.join(", ");
  }
  if (resourceType === "engineer") {
    return `${resource.specialization} · ${resource.experience_years} yrs experience`;
  }
  if (resourceType === "labour_team") {
    return `${(resource.skills || []).join(", ")} · ${resource.team_size} workers`;
  }
  return "";
}

/**
 * DAY 10 ADDITION: optional compare-selection checkbox (Task 10 -
 * "Allow a client to select multiple supplier/material options").
 * Only rendered when the caller passes `onToggleCompare`, so Engineer/
 * LabourTeam cards (which don't have a comparison feature yet) are
 * unaffected.
 *
 * Props (all optional, additive to the original contract):
 *   showCompareCheckbox: boolean
 *   isSelectedForCompare: boolean
 *   onToggleCompare: (resourceId) => void
 */
export function ResourceCard({
  resource,
  resourceType,
  onOpenDetail,
  onRequest,
  showCompareCheckbox = false,
  isSelectedForCompare = false,
  onToggleCompare,
}) {
  const hasAvailability = resourceType === "engineer" || resourceType === "labour_team";
  const resourceId = resource[idFieldFor(resourceType)];

  return (
    <div className="illam-card illam-resource-card" role="article">
      <div className="illam-resource-card__header">
        {showCompareCheckbox && (
          <label className="illam-resource-card__compare-toggle">
            <input
              type="checkbox"
              checked={isSelectedForCompare}
              onChange={() => onToggleCompare(resourceId)}
              aria-label={`Add ${resource.business_name || "this option"} to comparison`}
            />
            <span className="illam-visually-hidden">Add to compare</span>
          </label>
        )}
        <h3 className="illam-resource-card__title">
          {primaryLabel(resource, resourceType)}
        </h3>
        <VerificationBadge status={resource.verification_status} />
      </div>

      <p className="illam-resource-card__subtitle">
        {secondaryLabel(resource, resourceType)}
      </p>

      {resource.rating != null && (
        <p className="illam-resource-card__rating">
          ⭐ {resource.rating.toFixed(1)}
          {resource.review_count != null && ` (${resource.review_count} reviews)`}
        </p>
      )}

      {resource.location && (
        <p className="illam-resource-card__location">
          📍 {resource.location.city || "Service area"}
          {resource.service_radius_km != null &&
            ` · within ${resource.service_radius_km}km`}
        </p>
      )}

      {hasAvailability && (
        <div className="illam-resource-card__availability">
          <AvailabilityBadge status={resource.availability_status} />
          {resource.current_project_ref && (
            <span className="illam-text-secondary">
              Current: {resource.current_project_ref}
            </span>
          )}
          {resource.expected_completion && (
            <span className="illam-text-secondary">
              Expected completion: {resource.expected_completion}
            </span>
          )}
          {resource.next_available_date && (
            <span className="illam-text-secondary">
              Next available: {resource.next_available_date}
            </span>
          )}
        </div>
      )}

      {resourceType === "supplier" && Array.isArray(resource.materials) && (
        <div className="illam-resource-card__availability">
          {/* DAY 10 ADDITION (Task 7): supplier cards previously showed
              no availability at all. A supplier can list several
              materials with different availability, so this shows the
              best (most available) status among listed materials, which
              is what actually determines whether "View Profile" is
              worth clicking - the profile page (Task 11) then shows the
              full per-material breakdown. */}
          <MaterialAvailabilityBadge status={bestMaterialAvailability(resource.materials)} />
        </div>
      )}

      <div className="illam-resource-card__actions">
        <button
          className="illam-button illam-button--secondary"
          onClick={() => onOpenDetail(resourceId)}
        >
          View Profile
        </button>
        <button
          className="illam-button illam-button--primary"
          onClick={() => onRequest(resourceId)}
        >
          Request
        </button>
      </div>
    </div>
  );
}

/** Returns the "best" (most-available) status among a supplier's listed
 * materials, or null if none have a known status - never guesses. */
function bestMaterialAvailability(materials) {
  const RANK = { Available: 0, "Partially available": 1, Booked: 2, Unavailable: 3 };
  const known = materials.map((m) => m.availability_status).filter((s) => s in RANK);
  if (known.length === 0) return null;
  known.sort((a, b) => RANK[a] - RANK[b]);
  return known[0];
}

function idFieldFor(resourceType) {
  return (
    { supplier: "supplier_id", engineer: "engineer_id", labour_team: "team_id" }[
      resourceType
    ] || "id"
  );
}
