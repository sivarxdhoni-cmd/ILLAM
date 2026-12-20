/**
 * ILLAM Frontend - Centralized Authenticated API Client
 * frontend/src/features/resource-discovery/api/resourcesApi.js
 *
 * Uses Bearer token from localStorage ("illam_token") instead of
 * hardcoded DEV_USER_ID query parameters, and safely handles 204 No Content.
 */

const API_BASE = "/api/v1";
const TOKEN_KEY = "illam_token";

export function getAuthToken() {
  try {
    return window.localStorage.getItem(TOKEN_KEY) || "";
  } catch {
    return "";
  }
}

export function setAuthToken(token) {
  try {
    if (token) window.localStorage.setItem(TOKEN_KEY, token);
    else window.localStorage.removeItem(TOKEN_KEY);
  } catch {
    // ignore storage errors
  }
}

export async function request(path, { method = "GET", body, params, base = API_BASE } = {}) {
  const url = new URL(base + path, window.location.origin);
  if (params) {
    Object.entries(params).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== "") {
        url.searchParams.set(key, value);
      }
    });
  }

  const headers = { "Content-Type": "application/json" };
  const token = getAuthToken();
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(url.toString(), {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  if (!response.ok) {
    const errorBody = await response.json().catch(() => ({}));
    const message =
      errorBody?.error?.message || errorBody?.detail || `Request failed: ${response.status}`;
    throw new Error(message);
  }

  if (response.status === 204) {
    return null;
  }
  const text = await response.text();
  if (!text) return null;
  return JSON.parse(text);
}

function normalizeSearchResponse(raw) {
  if (Array.isArray(raw)) {
    return {
      items: raw,
      pagination: { total_count: raw.length, limit: raw.length, offset: 0, has_more: false },
    };
  }
  return { items: raw?.data || [], pagination: raw?.pagination || null };
}

export const suppliersApi = {
  search: (filters) => request("/suppliers", { params: filters }).then(normalizeSearchResponse),
  get: (id) => request(`/suppliers/${id}`),
  create: (data) => request("/suppliers", { method: "POST", body: data }),
  update: (id, data) => request(`/suppliers/${id}`, { method: "PATCH", body: data }),
  verify: (id, newStatus) =>
    request(`/suppliers/${id}/verification`, { method: "PATCH", body: { new_status: newStatus } }),
};

export const engineersApi = {
  search: (filters) => request("/engineers", { params: filters }).then(normalizeSearchResponse),
  get: (id) => request(`/engineers/${id}`),
  create: (data) => request("/engineers", { method: "POST", body: data }),
  update: (id, data) => request(`/engineers/${id}`, { method: "PATCH", body: data }),
  verify: (id, newStatus) =>
    request(`/engineers/${id}/verification`, { method: "PATCH", body: { new_status: newStatus } }),
};

export const labourTeamsApi = {
  search: (filters) => request("/labour-teams", { params: filters }).then(normalizeSearchResponse),
  get: (id) => request(`/labour-teams/${id}`),
  create: (data) => request("/labour-teams", { method: "POST", body: data }),
  verify: (id, newStatus) =>
    request(`/labour-teams/${id}/verification`, { method: "PATCH", body: { new_status: newStatus } }),
};

export const materialsApi = {
  compare: (category) => request(`/materials/${encodeURIComponent(category)}/compare`),
};

export const authApi = {
  register: (payload) => request("/auth/register", { method: "POST", body: payload }),
  login: (payload) => request("/auth/login", { method: "POST", body: payload }),
  me: () => request("/auth/me"),
  notifications: () => request("/auth/notifications"),
  markRead: (id) => request(`/auth/notifications/${id}/read`, { method: "PATCH" }),
};

export const platformApi = {
  evaluatePlan: (payload) => request("/planning/evaluate", { method: "POST", body: payload }),
  listDesigns: (projectId) => request(`/projects/${projectId}/designs`),
  createDesign: (projectId, payload) =>
    request(`/projects/${projectId}/designs`, { method: "POST", body: payload }),
  updateDesign: (designId, payload) =>
    request(`/designs/${designId}`, { method: "PATCH", body: payload }),
  toggleFavoriteDesign: (designId) =>
    request(`/designs/${designId}/favorite`, { method: "POST" }),
  approveDesign: (designId) =>
    request(`/designs/${designId}/approve`, { method: "POST" }),
  listOrders: (params) => request("/orders", { params }),
  createOrder: (payload) => request("/orders", { method: "POST", body: payload }),
  submitQuote: (orderId, payload) =>
    request(`/orders/${orderId}/quote`, { method: "PATCH", body: payload }),
  updateOrderStatus: (orderId, payload) =>
    request(`/orders/${orderId}/status`, { method: "PATCH", body: payload }),
  confirmOrder: (orderId, payload) =>
    request(`/orders/${orderId}/confirm`, { method: "PATCH", body: payload }),
  listProgress: (projectId) => request(`/projects/${projectId}/progress`),
  addProgress: (projectId, payload) =>
    request(`/projects/${projectId}/progress`, { method: "POST", body: payload }),
  uploadProgressPhoto: (projectId, payload) =>
    request(`/projects/${projectId}/progress/upload-photo`, { method: "POST", body: payload }),
  getBudget: (projectId) => request(`/projects/${projectId}/budget`),
  addExpense: (projectId, payload) =>
    request(`/projects/${projectId}/expenses`, { method: "POST", body: payload }),
  myListings: () => request("/my-listings"),
  adminOverview: () => request("/admin/overview"),
  adminUsers: () => request("/admin/users"),
};
