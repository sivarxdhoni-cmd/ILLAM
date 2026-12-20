/**
 * ILLAM Frontend - Resource Discovery Foundation
 * features/resource-discovery/api/resourcesApi.js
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

 * Thin API client wrapping the backend routes defined in
 * backend/app/resources/routers.py, following the Day 7 API-client
 * convention (Day 5 Section 3.2: centralized API layer, one function
 * set per backend module).
 */

const API_BASE = "/api/v1";

export async function request(path, { method = "GET", body, params } = {}) {
  const url = new URL(API_BASE + path, window.location.origin);
  if (params) {
    Object.entries(params).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== "") {
        url.searchParams.set(key, value);
      }
    });
  }

  const response = await fetch(url.toString(), {
    method,
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: body ? JSON.stringify(body) : undefined,
  });

  if (!response.ok) {
    const errorBody = await response.json().catch(() => ({}));
    // Two error shapes exist across this codebase's own backend modules:
    // app/resources uses {error: {message}}, app/projects uses FastAPI's
    // standard {detail}. Found by inspection after a real 422 rendered as
    // an unhelpful "Request failed: 422" instead of the actual validation
    // message - both are unwrapped here so neither module's errors are
    // ever downgraded to a generic message.
    const message = errorBody?.error?.message || errorBody?.detail || `Request failed: ${response.status}`;
    throw new Error(message);
  }
  return response.json();
}

/**
 * DAY 10 UPDATE: the search endpoints now return a paginated envelope
 * ({ data, pagination }, per the Day 7 API response-model convention)
 * instead of a bare array, so the client can render "Showing 1-20 of 47"
 * and a load-more control (Task 14/16) without a second request.
 * Normalized here so every caller gets the same { items, pagination } shape
 * regardless of which resource type they searched.
 */
function normalizeSearchResponse(raw) {
  if (Array.isArray(raw)) {
    // Defensive fallback in case an older/un-migrated endpoint still
    // returns a bare array - don't crash the UI over a response-shape
    // mismatch, just treat it as a single unpaginated page.
    return { items: raw, pagination: { total_count: raw.length, limit: raw.length, offset: 0, has_more: false } };
  }
  return { items: raw.data || [], pagination: raw.pagination || null };
}

export const suppliersApi = {
  search: (filters) => request("/suppliers", { params: filters }).then(normalizeSearchResponse),
  get: (id) => request(`/suppliers/${id}`),
  create: (data) => request("/suppliers", { method: "POST", body: data }),
  update: (id, data) => request(`/suppliers/${id}`, { method: "PATCH", body: data }),
};

export const engineersApi = {
  search: (filters) => request("/engineers", { params: filters }).then(normalizeSearchResponse),
  get: (id) => request(`/engineers/${id}`),
  create: (data) => request("/engineers", { method: "POST", body: data }),
};

export const labourTeamsApi = {
  search: (filters) => request("/labour-teams", { params: filters }).then(normalizeSearchResponse),
  get: (id) => request(`/labour-teams/${id}`),
  create: (data) => request("/labour-teams", { method: "POST", body: data }),
};

export const materialsApi = {
  compare: (category) => request(`/materials/${category}/compare`),
};
