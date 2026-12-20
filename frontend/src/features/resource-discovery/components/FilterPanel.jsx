/**
 * ILLAM Frontend - Resource Discovery Foundation
 * features/resource-discovery/components/FilterPanel.jsx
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

 * ONE reusable filter panel, configured by a `fields` prop describing
 * which filters to render, rather than three separate hand-built panels
 * for Suppliers/Engineers/Labour Teams (Task 6: "reusable UI components
 * instead of separate duplicated components").
 *
 * Example usage (Engineer Discovery page):
 *   <FilterPanel
 *     fields={[
 *       { key: "specialization", label: "Specialization", type: "select", options: SPECIALIZATIONS },
 *       { key: "max_distance_km", label: "Distance (km)", type: "number" },
 *       { key: "min_experience_years", label: "Min. experience (yrs)", type: "number" },
 *       { key: "min_rating", label: "Min. rating", type: "number" },
 *       { key: "max_budget", label: "Max budget", type: "number" },
 *       { key: "availability", label: "Availability", type: "select", options: AVAILABILITY_STATUSES },
 *     ]}
 *     values={filterValues}
 *     onChange={setFilterValues}
 *   />
 */

import React from "react";

export function FilterPanel({ fields, values, onChange }) {
  function handleFieldChange(key, value) {
    onChange({ ...values, [key]: value === "" ? undefined : value });
  }

  return (
    <div className="illam-filter-panel" role="search" aria-label="Filters">
      {fields.map((field) => (
        <div className="illam-filter-panel__field" key={field.key}>
          <label htmlFor={`filter-${field.key}`}>{field.label}</label>

          {field.type === "select" ? (
            <select
              id={`filter-${field.key}`}
              value={values[field.key] ?? ""}
              onChange={(e) => handleFieldChange(field.key, e.target.value)}
            >
              <option value="">Any</option>
              {field.options.map((opt) => (
                <option key={opt} value={opt}>
                  {opt}
                </option>
              ))}
            </select>
          ) : (
            <input
              id={`filter-${field.key}`}
              type={field.type === "number" ? "number" : "text"}
              value={values[field.key] ?? ""}
              onChange={(e) => handleFieldChange(field.key, e.target.value)}
            />
          )}
        </div>
      ))}

      <button
        type="button"
        className="illam-button illam-button--ghost"
        onClick={() => onChange({})}
      >
        Clear filters
      </button>
    </div>
  );
}
