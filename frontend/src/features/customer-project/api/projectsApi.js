/**
 * ILLAM Frontend - features/customer-project/api/projectsApi.js
 * Day 14/15. Reuses the existing `request()` helper from resource-discovery
 * (not duplicated) - same base client, same error-handling conventions.
 *
 * DAY 15 REWRITE: the previous version of this file called endpoints that
 * do not exist in the real backend (`/projects/{id}/dashboard`, a
 * combined `PATCH /stages/{id}`) - found by inspecting the actual
 * app/projects/routers.py rather than assuming the old file was correct.
 * This version matches the real routes exactly:
 *   - GET  /projects?owner=...            (owner is REQUIRED, not optional)
 *   - GET  /projects/{id}/current-stage   (not /dashboard - no such route)
 *   - PATCH /stages/{id}/status           (status only)
 *   - GET  /projects/{id}/schedule        (Day 15 - stages+timeline+progress)
 *   - PATCH /stages/{id}/schedule         (Day 15 - reschedule dates)
 *
 * Auth: the real router's dev-auth stub reads x_user_id/x_user_role as
 * QUERY params (not headers, unlike resources/routers.py's stub) - so
 * every authenticated call below passes them via `params`, matching
 * request()'s existing params-to-querystring behavior.
 */

import { request } from "../../resource-discovery/api/resourcesApi";

const DEV_USER_ID = "customer-demo-user"; // placeholder until real auth exists (Day 9-14 pattern)

export const projectsApi = {
  create: (payload) =>
    request("/projects", { method: "POST", body: payload, params: { x_user_id: DEV_USER_ID } }),

  get: (id) => request(`/projects/${id}`),

  list: (ownerUserId = DEV_USER_ID) => request("/projects", { params: { owner: ownerUserId } }),

  update: (id, payload) =>
    request(`/projects/${id}`, { method: "PATCH", body: payload, params: { x_user_id: DEV_USER_ID } }),

  listStages: (id) => request(`/projects/${id}/stages`),

  getCurrentStage: (id) => request(`/projects/${id}/current-stage`),

  updateStageStatus: (stageId, status) =>
    request(`/stages/${stageId}/status`, {
      method: "PATCH", body: { status }, params: { x_user_id: DEV_USER_ID },
    }),

  // --- Day 15: Scheduling ---
  getSchedule: (id) => request(`/projects/${id}/schedule`),

  updateStageSchedule: (stageId, payload) =>
    request(`/stages/${stageId}/schedule`, {
      method: "PATCH", body: payload, params: { x_user_id: DEV_USER_ID },
    }),

  // --- Day 16: Engineer/Labour Assignments ---
  listStageAssignments: (stageId) => request(`/stages/${stageId}/assignments`),

  assignResource: (stageId, resourceType, resourceId) =>
    request(`/stages/${stageId}/assignments`, {
      method: "POST", body: { resource_type: resourceType, resource_id: resourceId },
      params: { x_user_id: DEV_USER_ID },
    }),

  removeAssignment: (assignmentId) =>
    request(`/assignments/${assignmentId}`, {
      method: "DELETE", params: { x_user_id: DEV_USER_ID },
    }),
};
