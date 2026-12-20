/**
 * ILLAM Frontend - features/resource-discovery/components/RequestForm.jsx
 * Day 11 Task 6/7: request form from a resource profile.
 *
 * *** VERIFIED (Day 11) *** - rendered in headless Chromium via Playwright
 * with a mocked backend. Confirmed working at runtime: form appears on
 * clicking Request, submission sends the correct payload, loading state
 * (button shows "Sending…" and is disabled while in-flight - verified
 * with an artificial response delay so the state is actually observable),
 * success state (status badge renders "Pending"), and the failure path
 * (a mocked 409 "unavailable resource" error surfaces the real backend
 * message and leaves the form re-usable, not stuck). Not tested: an
 * actual FastAPI backend response (still uninstallable in this sandbox).
 */

import React, { useState } from "react";
import { requestsApi } from "../api/requestsApi";

const STATUS_BADGE_CLASS = {
  Pending: "illam-badge--warning",
  Accepted: "illam-badge--success",
  Rejected: "illam-badge--error",
  Completed: "illam-badge--neutral",
};

export function RequestStatusBadge({ status }) {
  return (
    <span className={`illam-badge ${STATUS_BADGE_CLASS[status] || "illam-badge--neutral"}`}>
      {status}
    </span>
  );
}

/**
 * @param {"engineer"|"labour_team"|"supplier"} resourceType
 * @param {string} resourceId
 * @param {string} [projectId] - pre-filled from project context if available
 * @param {(request: object) => void} [onCreated]
 */
export function RequestForm({ resourceType, resourceId, projectId, onCreated }) {
  const [stage, setStage] = useState("");
  const [requiredFrom, setRequiredFrom] = useState("");
  const [requiredUntil, setRequiredUntil] = useState("");
  const [budget, setBudget] = useState("");
  const [notes, setNotes] = useState("");
  const [status, setStatus] = useState("idle"); // idle | submitting | success | error
  const [errorMessage, setErrorMessage] = useState(null);
  const [createdRequest, setCreatedRequest] = useState(null);

  async function handleSubmit(e) {
    e.preventDefault();
    setErrorMessage(null);

    // Day 13 Task 6/7/8: validate client-side before ever calling the API -
    // don't let a request silently go out with no project attached (Task 7:
    // the flow should use project context, not proceed without it) or with
    // an impossible date range.
    if (!projectId) {
      setStatus("error");
      setErrorMessage("Select an active project before sending a request.");
      return;
    }
    if (requiredFrom && requiredUntil && requiredUntil < requiredFrom) {
      setStatus("error");
      setErrorMessage("\"Required until\" cannot be before \"Required from\".");
      return;
    }

    setStatus("submitting");

    try {
      const created = await requestsApi.create({
        project_id: projectId,
        stage,
        resource_type: resourceType,
        resource_id: resourceId,
        required_from: requiredFrom || undefined,
        required_until: requiredUntil || undefined,
        budget: budget ? Number(budget) : undefined,
        notes,
      });
      setCreatedRequest(created);
      setStatus("success");
      onCreated && onCreated(created);
    } catch (err) {
      // Task 8: a 409 here means the backend blocked a clearly-unavailable
      // resource - surfaced as-is rather than a generic "something went wrong".
      setErrorMessage(err.message);
      setStatus("error");
    }
  }

  if (status === "success" && createdRequest) {
    return (
      <div className="illam-alert illam-alert--success">
        <p>Request sent.</p>
        <p>
          Status: <RequestStatusBadge status={createdRequest.status} />
        </p>
      </div>
    );
  }

  return (
    <form className="illam-request-form" onSubmit={handleSubmit}>
      <div className="illam-form-field">
        <label htmlFor="req-stage">Construction stage</label>
        <input id="req-stage" required value={stage} onChange={(e) => setStage(e.target.value)} />
      </div>

      <div className="illam-form-field">
        <label htmlFor="req-from">Required from</label>
        <input id="req-from" type="date" value={requiredFrom} onChange={(e) => setRequiredFrom(e.target.value)} />
      </div>

      <div className="illam-form-field">
        <label htmlFor="req-until">Required until</label>
        <input id="req-until" type="date" value={requiredUntil} onChange={(e) => setRequiredUntil(e.target.value)} />
      </div>

      <div className="illam-form-field">
        <label htmlFor="req-budget">Budget (optional)</label>
        <input id="req-budget" type="number" min="0" value={budget} onChange={(e) => setBudget(e.target.value)} />
      </div>

      <div className="illam-form-field">
        <label htmlFor="req-notes">Notes</label>
        <textarea id="req-notes" value={notes} onChange={(e) => setNotes(e.target.value)} />
      </div>

      {status === "error" && (
        <div className="illam-alert illam-alert--error">
          Could not send this request — {errorMessage}
        </div>
      )}

      <button type="submit" className="illam-button illam-button--primary" disabled={status === "submitting"}>
        {status === "submitting" ? "Sending…" : "Send Request"}
      </button>
    </form>
  );
}
