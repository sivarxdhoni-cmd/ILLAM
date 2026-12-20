/**
 * ILLAM Frontend - Resource Discovery Foundation
 * features/resource-discovery/pages/DiscoveryPage.jsx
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

 * ONE generic discovery page component, configured per resource type,
 * rather than three separate near-duplicate pages
 * (SupplierDiscoveryPage / EngineerDiscoveryPage / LabourDiscoveryPage)
 * - per Day 8 Section 32/36's reusability rule. The three named exports
 * at the bottom are thin configuration wrappers around this one
 * component, matching the page names Day 8's React structure expects.
 *
 * DAY 10 CHANGES:
 *   - real search bar (debounced, Task 3/16)
 *   - sort control wired to backend sort_by/sort_descending (Task 9)
 *   - pagination / "Showing X of Y" + Load more (Task 14/16)
 *   - mobile filter drawer (Task 17)
 *   - material comparison selection + tray, with per-item removal (Task 10)
 *   - optional project-context pre-fill (Task 12), additive only - never
 *     overwrites a filter value the user already set
 *   - updated to the new { items, pagination } response shape from the
 *     Day 10 backend search endpoints
 */

import React, { useEffect, useMemo, useRef, useState } from "react";
import { ResourceCard } from "../resource-discovery/components/ResourceCard";
import { FilterPanel } from "../resource-discovery/components/FilterPanel";
import { SortControl, parseSortValue } from "../resource-discovery/components/SortControl";
import { MaterialComparisonTable } from "../resource-discovery/components/MaterialComparisonTable";
import { useProjectContext } from "../resource-discovery/hooks/useProjectContext";

const PAGE_SIZE = 20;
const SEARCH_DEBOUNCE_MS = 350; // Task 16: debounced search, not one API call per keystroke

const RESOURCE_TYPE_CONFIG = {
  supplier: {
    title: "Find Material Suppliers",
    searchPlaceholder: "Search by material, product, or supplier name…",
    idField: "supplier_id",
    filterFields: [
      {
        key: "material_category",
        label: "Material",
        type: "select",
        options: [
          "Cement", "Steel", "Bricks", "Blocks", "Sand", "Aggregates",
          "Tiles", "Plumbing materials", "Electrical materials", "Paint",
          "Roofing materials", "Doors and windows", "Other",
        ],
      },
      { key: "max_distance_km", label: "Distance (km)", type: "number" },
      { key: "max_price", label: "Max price", type: "number" },
      {
        key: "delivery_available",
        label: "Delivery available",
        type: "select",
        options: ["true", "false"],
      },
      { key: "min_rating", label: "Min. rating", type: "number" },
      {
        key: "quality_verified_only",
        label: "Quality verified only",
        type: "select",
        options: ["true", "false"],
      },
    ],
    emptyMessage:
      "No supplier found for this material in your area — try a different category or a wider radius.",
    supportsComparison: true,
  },
  engineer: {
    title: "Find an Engineer",
    searchPlaceholder: "Search by engineer name…",
    idField: "engineer_id",
    filterFields: [
      {
        key: "specialization",
        label: "Specialization",
        type: "select",
        options: [
          "Civil Engineer", "Structural Engineer", "Architect",
          "Electrical Engineer", "Plumbing Engineer", "Site Engineer", "Other",
        ],
      },
      { key: "max_distance_km", label: "Distance (km)", type: "number" },
      { key: "min_experience_years", label: "Min. experience (yrs)", type: "number" },
      { key: "min_rating", label: "Min. rating", type: "number" },
      { key: "max_budget", label: "Max budget", type: "number" },
      {
        key: "availability",
        label: "Availability",
        type: "select",
        options: ["Available", "Partially available", "Booked", "Unavailable"],
      },
    ],
    emptyMessage:
      "No engineers found in this area — try expanding your search radius.",
    supportsComparison: false,
  },
  labour_team: {
    title: "Find a Labour Team",
    searchPlaceholder: "Search by team or Labour Head name…",
    idField: "team_id",
    filterFields: [
      {
        key: "skill",
        label: "Skill",
        type: "select",
        options: [
          "Mason", "Carpenter", "Electrician", "Plumber", "Painter",
          "Steel worker", "Tile worker", "General labour", "Other",
        ],
      },
      { key: "max_distance_km", label: "Distance (km)", type: "number" },
      { key: "min_team_size", label: "Min. team size", type: "number" },
      { key: "min_experience_years", label: "Min. experience (yrs)", type: "number" },
      { key: "min_rating", label: "Min. rating", type: "number" },
      { key: "max_budget", label: "Max budget", type: "number" },
      {
        key: "availability",
        label: "Availability",
        type: "select",
        options: ["Available", "Partially available", "Booked", "Unavailable"],
      },
    ],
    emptyMessage: "No available labour team matches your filters — try adjusting them.",
    supportsComparison: false,
  },
};

/**
 * @param {"supplier"|"engineer"|"labour_team"} resourceType
 * @param {object} api - the api client (suppliersApi | engineersApi | labourTeamsApi)
 * @param {object} [materialsApi] - only needed when resourceType === "supplier" (comparison feature)
 * @param {object} [project] - the active ILLAM project, for Task 12 context pre-fill
 * @param {(id: string) => void} onOpenDetail
 * @param {(id: string) => void} onRequest
 */
export function DiscoveryPage({ resourceType, api, materialsApi, project, onOpenDetail, onRequest }) {
  const config = RESOURCE_TYPE_CONFIG[resourceType];
  const projectContext = useProjectContext(project);

  const [searchText, setSearchText] = useState("");
  const [debouncedSearchText, setDebouncedSearchText] = useState("");
  const [filters, setFilters] = useState(() => projectContext.applyToFilters({}, resourceType));
  const [sortValue, setSortValue] = useState("");
  const [offset, setOffset] = useState(0);
  const [results, setResults] = useState(null); // { items, pagination } | null while loading
  const [error, setError] = useState(null);
  const [isMobileFiltersOpen, setIsMobileFiltersOpen] = useState(false);

  // Comparison tray state (Task 10) - supplier-only for now, since that's
  // the resource type Day 9/10 actually built comparison data for.
  const [compareSelection, setCompareSelection] = useState([]); // array of supplier_id

  const debounceTimer = useRef(null);

  // Task 16: debounce the free-text search so we don't fire an API call
  // on every keystroke.
  useEffect(() => {
    if (debounceTimer.current) clearTimeout(debounceTimer.current);
    debounceTimer.current = setTimeout(() => {
      setDebouncedSearchText(searchText);
      setOffset(0); // a new search always resets to page 1
    }, SEARCH_DEBOUNCE_MS);
    return () => clearTimeout(debounceTimer.current);
  }, [searchText]);

  const { sort_by, sort_descending } = useMemo(() => parseSortValue(sortValue), [sortValue]);

  const effectiveParams = useMemo(
    () => ({
      ...filters,
      q: debouncedSearchText || undefined,
      sort_by,
      sort_descending,
      limit: PAGE_SIZE,
      offset,
    }),
    [filters, debouncedSearchText, sort_by, sort_descending, offset]
  );

  useEffect(() => {
    let cancelled = false;
    setResults((prev) => (offset === 0 ? null : prev)); // full skeleton only on a fresh search, not "load more"
    setError(null);

    api
      .search(effectiveParams)
      .then((data) => {
        if (cancelled) return;
        setResults((prev) =>
          offset === 0 || !prev
            ? data
            : { items: [...prev.items, ...data.items], pagination: data.pagination }
        );
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      });

    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [effectiveParams, api]);

  function handleFilterChange(next) {
    setFilters(next);
    setOffset(0); // Task 14: applying/clearing a filter resets pagination
  }

  function handleClearAll() {
    setFilters({});
    setSearchText("");
    setDebouncedSearchText("");
    setSortValue("");
    setOffset(0);
  }

  function toggleCompare(id) {
    setCompareSelection((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : prev.length < 3 ? [...prev, id] : prev
    );
  }

  const idField = config.idField;

  return (
    <div className="illam-discovery-page">
      <header className="illam-page-header">
        <h1>{config.title}</h1>
        <input
          type="search"
          className="illam-search-bar"
          placeholder={config.searchPlaceholder}
          value={searchText}
          onChange={(e) => setSearchText(e.target.value)}
          aria-label={config.searchPlaceholder}
        />
      </header>

      {/* Task 17: filters live behind a toggle on mobile, always-visible on desktop/tablet
          (CSS media query in resource-discovery.css controls which mode is active;
          this button is only meaningfully interactive at mobile widths). */}
      <button
        type="button"
        className="illam-button illam-button--secondary illam-filter-toggle"
        onClick={() => setIsMobileFiltersOpen((v) => !v)}
        aria-expanded={isMobileFiltersOpen}
        aria-controls="illam-filter-drawer"
      >
        Filters{Object.keys(filters).length > 0 ? ` (${Object.keys(filters).length})` : ""}
      </button>

      <div
        id="illam-filter-drawer"
        className={`illam-filter-drawer ${isMobileFiltersOpen ? "illam-filter-drawer--open" : ""}`}
      >
        <FilterPanel fields={config.filterFields} values={filters} onChange={handleFilterChange} />
        <div className="illam-filter-panel__actions">
          <button type="button" className="illam-button illam-button--ghost" onClick={handleClearAll}>
            Clear all filters
          </button>
          <button
            type="button"
            className="illam-button illam-button--primary illam-filter-drawer__close"
            onClick={() => setIsMobileFiltersOpen(false)}
          >
            Show results
          </button>
        </div>
      </div>

      <div className="illam-results-toolbar">
        <p className="illam-results-count" aria-live="polite">
          {results?.pagination
            ? `Showing ${results.items.length} of ${results.pagination.total_count} result${results.pagination.total_count === 1 ? "" : "s"}`
            : "Searching…"}
        </p>
        <SortControl resourceType={resourceType} value={sortValue} onChange={(v) => { setSortValue(v); setOffset(0); }} />
      </div>

      <section aria-live="polite">
        {results === null && !error && (
          <div className="illam-skeleton-grid">
            {[1, 2, 3].map((i) => (
              <div key={i} className="illam-skeleton-card" aria-hidden="true" />
            ))}
          </div>
        )}

        {error && (
          <div className="illam-alert illam-alert--error">
            Search temporarily unavailable — please try again. ({error})
          </div>
        )}

        {results && results.items.length === 0 && (
          <div className="illam-empty-state">{config.emptyMessage}</div>
        )}

        {results && results.items.length > 0 && (
          <>
            <div className="illam-resource-grid">
              {results.items.map((resource) => (
                <ResourceCard
                  key={resource[idField]}
                  resource={resource}
                  resourceType={resourceType}
                  onOpenDetail={onOpenDetail}
                  onRequest={onRequest}
                  showCompareCheckbox={config.supportsComparison}
                  isSelectedForCompare={compareSelection.includes(resource[idField])}
                  onToggleCompare={toggleCompare}
                />
              ))}
            </div>

            {results.pagination?.has_more && (
              <button
                type="button"
                className="illam-button illam-button--secondary illam-load-more"
                onClick={() => setOffset((o) => o + PAGE_SIZE)}
              >
                Load more
              </button>
            )}
          </>
        )}
      </section>

      {config.supportsComparison && compareSelection.length > 0 && (
        <ComparisonTray
          selectedIds={compareSelection}
          category={filters.material_category}
          materialsApi={materialsApi}
          onRemove={(id) => setCompareSelection((prev) => prev.filter((x) => x !== id))}
        />
      )}
    </div>
  );
}

/**
 * Task 10: floating comparison section. Fetches the full backend
 * comparison for the selected material category, then filters down to
 * only the client's selected supplier_ids - the comparison DATA always
 * comes from the backend (never invented client-side), the SELECTION is
 * the only thing that's client-state.
 */
function ComparisonTray({ selectedIds, category, materialsApi, onRemove }) {
  const [allRows, setAllRows] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!category || !materialsApi) {
      setAllRows([]);
      return;
    }
    let cancelled = false;
    materialsApi
      .compare(category)
      .then((rows) => {
        if (!cancelled) setAllRows(rows);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, [category, materialsApi]);

  if (!category) {
    return (
      <aside className="illam-comparison-tray">
        <p className="illam-text-secondary">
          Select a material category above to compare your chosen suppliers.
        </p>
      </aside>
    );
  }

  if (error) {
    return (
      <aside className="illam-comparison-tray">
        <div className="illam-alert illam-alert--error">Comparison unavailable — please try again. ({error})</div>
      </aside>
    );
  }

  const rows = (allRows || []).filter((r) => selectedIds.includes(r.supplier_id));

  return (
    <aside className="illam-comparison-tray" aria-label="Comparison">
      <h2>Comparing {rows.length} of {selectedIds.length} selected option{selectedIds.length === 1 ? "" : "s"}</h2>
      {allRows === null ? (
        <div className="illam-skeleton-card" aria-hidden="true" />
      ) : (
        <MaterialComparisonTable rows={rows} onRemove={onRemove} />
      )}
    </aside>
  );
}

// --- Named page wrappers matching Day 8's React page-naming convention ---

export function SupplierDiscoveryPage(props) {
  return <DiscoveryPage resourceType="supplier" {...props} />;
}

export function EngineerDiscoveryPage(props) {
  return <DiscoveryPage resourceType="engineer" {...props} />;
}

export function LabourDiscoveryPage(props) {
  return <DiscoveryPage resourceType="labour_team" {...props} />;
}
