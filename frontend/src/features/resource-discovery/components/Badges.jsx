/**
 * ILLAM Frontend - Resource Discovery Foundation
 * features/resource-discovery/components/VerificationBadge.jsx
 * features/resource-discovery/components/AvailabilityBadge.jsx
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

 */

import React from "react";

const AVAILABILITY_CONFIG = {
  Available: { icon: "🟢", labelClass: "illam-badge--success" },
  "Partially available": { icon: "🟡", labelClass: "illam-badge--warning" },
  Booked: { icon: "🔴", labelClass: "illam-badge--error" },
  Unavailable: { icon: "⚫", labelClass: "illam-badge--neutral" },
};

/**
 * DAY 10 FIX (Task 7): previously, a missing/null `status` fell back to
 * the "Unavailable" config - but "Unavailable" is a real, meaningful
 * status (the professional/team IS booked/unavailable), not the same
 * thing as "we don't have this data". Silently mapping "no data" onto
 * "Unavailable" is exactly the kind of fabricated-availability risk
 * Task 7 explicitly prohibits: a client seeing "⚫ Unavailable" would
 * reasonably assume ILLAM *knows* the engineer is unavailable, when
 * actually ILLAM simply has no information. Fixed to render a visually
 * distinct "unknown" state with its own honest copy.
 */
export function AvailabilityBadge({ status }) {
  if (status == null || status === "") {
    return (
      <span className="illam-badge illam-badge--neutral illam-badge--unknown">
        Availability information unavailable
      </span>
    );
  }
  const config = AVAILABILITY_CONFIG[status];
  if (!config) {
    // Unrecognized status string from the backend - fail safe the same
    // way, rather than guessing which of the four known states it means.
    return (
      <span className="illam-badge illam-badge--neutral illam-badge--unknown">
        Availability information unavailable
      </span>
    );
  }
  return (
    <span className={`illam-badge ${config.labelClass}`}>
      {config.icon} {status}
    </span>
  );
}

/**
 * Material/supplier-specific wording (Task 7 specifies different
 * language for materials - "Limited availability" / "Out of stock" -
 * than the professional/team 4-state model, even though the backend
 * reuses the same AvailabilityStatus enum values under the hood).
 */
const MATERIAL_AVAILABILITY_CONFIG = {
  Available: { icon: "🟢", labelClass: "illam-badge--success", label: "Available" },
  "Partially available": { icon: "🟡", labelClass: "illam-badge--warning", label: "Limited availability" },
  Booked: { icon: "🔴", labelClass: "illam-badge--error", label: "Out of stock" },
  Unavailable: { icon: "🔴", labelClass: "illam-badge--error", label: "Out of stock" },
};

export function MaterialAvailabilityBadge({ status }) {
  const config = status != null ? MATERIAL_AVAILABILITY_CONFIG[status] : null;
  if (!config) {
    return (
      <span className="illam-badge illam-badge--neutral illam-badge--unknown">
        Availability information unavailable
      </span>
    );
  }
  return (
    <span className={`illam-badge ${config.labelClass}`}>
      {config.icon} {config.label}
    </span>
  );
}

export function VerificationBadge({ status }) {
  if (status === "Verified") {
    return <span className="illam-badge illam-badge--success">✓ Verified</span>;
  }
  if (status === "Pending verification") {
    return <span className="illam-badge illam-badge--neutral">Pending Verification</span>;
  }
  if (status === "Rejected") {
    return <span className="illam-badge illam-badge--error">Not Verified</span>;
  }
  if (status === "Verification expired") {
    return <span className="illam-badge illam-badge--warning">Verification Expired</span>;
  }
  // Fail safe: never silently render nothing for an unknown status -
  // that could be mistaken for "verified" by omission.
  return <span className="illam-badge illam-badge--neutral">Unverified</span>;
}
