/**
 * ILLAM Frontend - features/customer-project/components/ConstructionStagesList.jsx
 * Day 14 Task 3, DAY 15 FIX: field names corrected to match the real
 * backend (`required_specialization` not `required_professional_specialization`),
 * and status updates now call the real `PATCH /stages/{id}/status`
 * endpoint via onUpdateStatus(stageId, status) - not a generic
 * onUpdateStatus(stageId, fullUpdatesObject) as the Day 14 version assumed.
 * Purely data-driven: renders whatever `stages` array is passed in.
 */

import React from "react";

const STATUS_BADGE_CLASS = {
  "Not Started": "illam-badge--neutral",
  "In Progress": "illam-badge--warning",
  Complete: "illam-badge--success",
  Delayed: "illam-badge--error",
};

export function ConstructionStagesList({ stages, onUpdateStatus, delayedStageIds = [] }) {
  if (!stages || stages.length === 0) {
    return <p className="illam-empty-state">No construction stages yet.</p>;
  }

  return (
    <ol className="illam-stages-list">
      {stages.map((stage) => (
        <li
          key={stage.stage_id}
          className={`illam-stage-item ${delayedStageIds.includes(stage.stage_id) ? "illam-stage-item--delayed" : ""}`}
        >
          <div className="illam-stage-item__header">
            <span className="illam-stage-item__name">{stage.sequence_order + 1}. {stage.name}</span>
            <span className={`illam-badge ${STATUS_BADGE_CLASS[stage.status] || "illam-badge--neutral"}`}>
              {stage.status}
            </span>
          </div>
          <div className="illam-stage-item__meta">
            {stage.required_specialization && <span>Professional: {stage.required_specialization}</span>}
            {stage.required_labour_skill && <span>Labour: {stage.required_labour_skill}</span>}
            {stage.required_materials && stage.required_materials.length > 0 && (
              <span>Materials: {stage.required_materials.join(", ")}</span>
            )}
          </div>
          {onUpdateStatus && (
            <select
              value={stage.status}
              onChange={(e) => onUpdateStatus(stage.stage_id, e.target.value)}
              aria-label={`Update status for ${stage.name}`}
            >
              {Object.keys(STATUS_BADGE_CLASS).map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
          )}
        </li>
      ))}
    </ol>
  );
}
