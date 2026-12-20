/**
 * ILLAM Frontend - features/resource-discovery/api/requestsApi.js
 * Day 11 Task 5/6: request creation/viewing, matching resourcesApi.js's
 * existing request() helper pattern.
 */

import { request } from "./resourcesApi";

export const requestsApi = {
  create: (payload) => request("/requests", { method: "POST", body: payload }),
  get: (id) => request(`/requests/${id}`),
  listForProject: (projectId) => request("/requests", { params: { project_id: projectId } }),
  updateStatus: (id, status) => request(`/requests/${id}/status`, { method: "PATCH", body: { status } }),
};
