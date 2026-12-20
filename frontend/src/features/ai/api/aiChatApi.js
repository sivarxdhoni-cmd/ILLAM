/**
 * ILLAM Frontend - features/ai/api/aiChatApi.js
 * Day 12 Task 6: minimal client for POST /api/ai/chat.
 * Day 20: now sends the same placeholder identity as projectsApi.js
 * (x_user_id query param), because the AI endpoints require the project
 * owner. This is NOT production auth.
 */

const AI_BASE_URL = "/api/ai";
// Placeholder identity - must match DEV_USER_ID in customer-project/api/projectsApi.js
const DEV_USER_ID = "customer-demo-user";

function withIdentity(path, extra = {}) {
  const params = new URLSearchParams({ x_user_id: DEV_USER_ID, ...extra });
  return `${AI_BASE_URL}${path}?${params.toString()}`;
}

export async function askIllam(projectId, message) {
  const res = await fetch(withIdentity("/chat"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ project_id: projectId, user_question: message }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `AI request failed (${res.status})`);
  }
  return res.json(); // { answer, model_version, project_id }
}

export async function getAiContext(projectId) {
  const res = await fetch(withIdentity(`/context/${encodeURIComponent(projectId)}`));
  if (!res.ok) throw new Error(`AI context request failed (${res.status})`);
  return res.json();
}
