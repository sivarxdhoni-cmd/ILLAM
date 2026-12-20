/**
 * ILLAM Frontend - features/customer-project/api/projectsApi.js
 * Authenticated client for projects, schedules, and stage assignments.
 */

import { request } from "../../resource-discovery/api/resourcesApi";

export const projectsApi = {
  create: (payload) => request("/projects", { method: "POST", body: payload }),

  get: (id) => request(`/projects/${id}`),

  list: () => request("/projects"),

  update: (id, payload) => request(`/projects/${id}`, { method: "PATCH", body: payload }),

  listStages: (id) => request(`/projects/${id}/stages`),

  getCurrentStage: (id) => request(`/projects/${id}/current-stage`),

  updateStageStatus: (stageId, status) =>
    request(`/stages/${stageId}/status`, { method: "PATCH", body: { status } }),

  getSchedule: (id) => request(`/projects/${id}/schedule`),

  updateStageSchedule: (stageId, payload) =>
    request(`/stages/${stageId}/schedule`, { method: "PATCH", body: payload }),

  listStageAssignments: (stageId) => request(`/stages/${stageId}/assignments`),

  assignResource: (stageId, resourceType, resourceId) =>
    request(`/stages/${stageId}/assignments`, {
      method: "POST",
      body: { resource_type: resourceType, resource_id: resourceId },
    }),

  removeAssignment: (assignmentId) =>
    request(`/assignments/${assignmentId}`, { method: "DELETE" }),
};
