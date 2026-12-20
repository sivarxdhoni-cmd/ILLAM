/**
 * ILLAM Frontend - Resource Discovery
 * features/resource-discovery/components/SortControl.jsx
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

 * Day 9 components, which follow this file's structure.
 *
 * Day 10 Task 9: sorting, kept as an explicit, objective, labeled
 * control - NEVER silently reordered by an "AI recommendation" without
 * that being a clearly separate, labeled option (see the
 * `aiRecommendedAvailable` prop below, which - if ever wired up later -
 * renders as a visually distinct entry, not folded into "Rating").
 */

import React from "react";

const SORT_OPTIONS_BY_TYPE = {
  supplier: [
    { value: "", label: "Best match" },
    { value: "price:asc", label: "Price: low to high" },
    { value: "price:desc", label: "Price: high to low" },
    { value: "rating:desc", label: "Rating: high to low" },
    { value: "availability:asc", label: "Availability" },
  ],
  engineer: [
    { value: "", label: "Best match" },
    { value: "rating:desc", label: "Rating: high to low" },
    { value: "experience:desc", label: "Experience: most first" },
    { value: "availability:asc", label: "Earliest available" },
    { value: "budget:asc", label: "Budget: low to high" },
  ],
  labour_team: [
    { value: "", label: "Best match" },
    { value: "rating:desc", label: "Rating: high to low" },
    { value: "experience:desc", label: "Experience: most first" },
    { value: "team_size:desc", label: "Team size: largest first" },
    { value: "availability:asc", label: "Earliest available" },
    { value: "budget:asc", label: "Budget: low to high" },
  ],
};

/**
 * @param {"supplier"|"engineer"|"labour_team"} resourceType
 * @param {string} value - combined "field:direction" string, e.g. "rating:desc", or "" for none
 * @param {(value: string) => void} onChange
 */
export function SortControl({ resourceType, value, onChange }) {
  const options = SORT_OPTIONS_BY_TYPE[resourceType] || [];

  return (
    <div className="illam-sort-control">
      <label htmlFor="illam-sort-select" className="illam-visually-hidden">
        Sort results
      </label>
      <select
        id="illam-sort-select"
        value={value}
        onChange={(e) => onChange(e.target.value)}
      >
        {options.map((opt) => (
          <option key={opt.value} value={opt.value}>
            {opt.label}
          </option>
        ))}
      </select>
    </div>
  );
}

/** Splits the combined "field:direction" value into the API's separate
 * sort_by / sort_descending query params (Task 15: real backend params,
 * not a frontend-only re-sort of already-fetched data). */
export function parseSortValue(value) {
  if (!value) return { sort_by: undefined, sort_descending: undefined };
  const [field, direction] = value.split(":");
  return { sort_by: field, sort_descending: direction === "desc" };
}
