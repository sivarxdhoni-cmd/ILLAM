/**
 * ILLAM Frontend - features/ai/api/aiChatApi.js
 * Authenticated client for /api/ai/{status,chat,context}.
 */

import { request } from "../../resource-discovery/api/resourcesApi";

export function getAiStatus() {
  return request("/status", { base: "/api/ai" });
}

export function askIllam(projectId, message) {
  return request("/chat", {
    base: "/api/ai",
    method: "POST",
    body: { project_id: projectId, user_question: message },
  });
}

export function getAiContext(projectId) {
  return request(`/context/${encodeURIComponent(projectId)}`, { base: "/api/ai" });
}
