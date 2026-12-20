/**
 * ILLAM Frontend - features/customer-project/components/ProjectCreationWizard.jsx
 * Day 14 Task 1 & 6, DAY 15 FIX: rewritten to match the REAL backend
 * schema (app/projects/models.py / schemas.py) rather than the Day 14
 * version's assumed field names, which were found by inspection to be
 * wrong: `budget` not `target_budget`, `dimensions.floors`/`plot_length_ft`/
 * `plot_width_ft` not top-level `floors`/`plot_length`/`plot_width`,
 * `bedrooms` (int) as a distinct field from `required_spaces`, and
 * `timeline_months` (int) instead of a `preferred_completion_date`.
 */

import React, { useState } from "react";
import { projectsApi } from "../api/projectsApi";

const PROJECT_TYPES = ["New Construction", "Renovation", "Extension", "Interior Only", "Other"];
const STEPS = ["Basics", "Dimensions", "Requirements", "Review"];

const emptyForm = {
  name: "", project_type: "New Construction", location: "",
  plot_length_ft: "", plot_width_ft: "", built_up_length_ft: "", built_up_width_ft: "",
  floors: "1", bedrooms: "3", required_spaces: "", construction_requirements: "",
  budget: "", timeline_months: "", special_requirements: "",
};

/** Mirrors validate_project() in app/projects/repository.py exactly,
 * so the customer sees the same rules client-side before ever hitting
 * the API (Task 1: 'show useful errors'). */
function validateForm(form) {
  const errors = [];
  if (!form.name.trim()) errors.push("Project name is required.");
  if (!form.location.trim()) errors.push("Location is required.");
  if (!form.budget || Number(form.budget) <= 0) errors.push("Target budget must be a positive number.");
  if (form.floors && Number(form.floors) < 1) errors.push("Number of floors must be at least 1.");
  if (form.bedrooms !== "" && Number(form.bedrooms) < 0) errors.push("Bedrooms cannot be negative.");
  if (form.timeline_months && Number(form.timeline_months) <= 0) {
    errors.push("Preferred completion timeline must be a positive number of months.");
  }
  return errors;
}

export function ProjectCreationWizard({ onCreated }) {
  const [step, setStep] = useState(0);
  const [form, setForm] = useState(emptyForm);
  const [errors, setErrors] = useState([]);
  const [status, setStatus] = useState("idle");

  function update(field, value) {
    setForm((prev) => ({ ...prev, [field]: value }));
  }

  function goNext() {
    if (step === STEPS.length - 2) {
      const validationErrors = validateForm(form);
      if (validationErrors.length > 0) {
        setErrors(validationErrors);
        return;
      }
    }
    setErrors([]);
    setStep((s) => Math.min(s + 1, STEPS.length - 1));
  }

  function goBack() {
    setErrors([]);
    setStep((s) => Math.max(s - 1, 0));
  }

  async function handleSubmit() {
    const validationErrors = validateForm(form);
    if (validationErrors.length > 0) {
      setErrors(validationErrors);
      return;
    }

    setStatus("submitting");
    setErrors([]);
    try {
      const created = await projectsApi.create({
        name: form.name, project_type: form.project_type, location: form.location,
        dimensions: {
          plot_length_ft: form.plot_length_ft ? Number(form.plot_length_ft) : null,
          plot_width_ft: form.plot_width_ft ? Number(form.plot_width_ft) : null,
          built_up_length_ft: form.built_up_length_ft ? Number(form.built_up_length_ft) : null,
          built_up_width_ft: form.built_up_width_ft ? Number(form.built_up_width_ft) : null,
          floors: Number(form.floors) || 1,
        },
        bedrooms: form.bedrooms ? Number(form.bedrooms) : 0,
        required_spaces: form.required_spaces ? form.required_spaces.split(",").map((s) => s.trim()).filter(Boolean) : [],
        construction_requirements: form.construction_requirements,
        budget: Number(form.budget),
        timeline_months: form.timeline_months ? Number(form.timeline_months) : undefined,
        special_requirements: form.special_requirements,
      });
      onCreated(created);
    } catch (err) {
      setStatus("error");
      setErrors([err.message]);
    }
  }

  return (
    <div className="illam-project-wizard">
      <div className="illam-wizard-progress" aria-label="Project creation progress">
        {STEPS.map((label, i) => (
          <span key={label} className={`illam-wizard-step ${i === step ? "illam-wizard-step--active" : ""} ${i < step ? "illam-wizard-step--done" : ""}`}>
            {i + 1}. {label}
          </span>
        ))}
      </div>

      {errors.length > 0 && (
        <div className="illam-alert illam-alert--error" role="alert">
          <ul>{errors.map((e) => <li key={e}>{e}</li>)}</ul>
        </div>
      )}

      {step === 0 && (
        <div className="illam-wizard-panel">
          <div className="illam-form-field">
            <label htmlFor="proj-name">Project / house name</label>
            <input id="proj-name" value={form.name} onChange={(e) => update("name", e.target.value)} />
          </div>
          <div className="illam-form-field">
            <label htmlFor="proj-type">Project type</label>
            <select id="proj-type" value={form.project_type} onChange={(e) => update("project_type", e.target.value)}>
              {PROJECT_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
            </select>
          </div>
          <div className="illam-form-field">
            <label htmlFor="proj-location">Location</label>
            <input id="proj-location" value={form.location} onChange={(e) => update("location", e.target.value)} />
          </div>
        </div>
      )}

      {step === 1 && (
        <div className="illam-wizard-panel">
          <div className="illam-form-field">
            <label htmlFor="proj-plot-length">Plot length (ft)</label>
            <input id="proj-plot-length" type="number" min="0" value={form.plot_length_ft} onChange={(e) => update("plot_length_ft", e.target.value)} />
          </div>
          <div className="illam-form-field">
            <label htmlFor="proj-plot-width">Plot width (ft)</label>
            <input id="proj-plot-width" type="number" min="0" value={form.plot_width_ft} onChange={(e) => update("plot_width_ft", e.target.value)} />
          </div>
          <div className="illam-form-field">
            <label htmlFor="proj-built-length">Built-up length (ft)</label>
            <input id="proj-built-length" type="number" min="0" value={form.built_up_length_ft} onChange={(e) => update("built_up_length_ft", e.target.value)} />
          </div>
          <div className="illam-form-field">
            <label htmlFor="proj-built-width">Built-up width (ft)</label>
            <input id="proj-built-width" type="number" min="0" value={form.built_up_width_ft} onChange={(e) => update("built_up_width_ft", e.target.value)} />
          </div>
          <div className="illam-form-field">
            <label htmlFor="proj-floors">Number of floors</label>
            <input id="proj-floors" type="number" min="1" value={form.floors} onChange={(e) => update("floors", e.target.value)} />
          </div>
        </div>
      )}

      {step === 2 && (
        <div className="illam-wizard-panel">
          <div className="illam-form-field">
            <label htmlFor="proj-bedrooms">Bedrooms</label>
            <input id="proj-bedrooms" type="number" min="0" value={form.bedrooms} onChange={(e) => update("bedrooms", e.target.value)} />
          </div>
          <div className="illam-form-field">
            <label htmlFor="proj-spaces">Other required spaces (comma-separated)</label>
            <input id="proj-spaces" placeholder="Pooja room, Home office" value={form.required_spaces} onChange={(e) => update("required_spaces", e.target.value)} />
          </div>
          <div className="illam-form-field">
            <label htmlFor="proj-requirements">Construction requirements</label>
            <textarea id="proj-requirements" value={form.construction_requirements} onChange={(e) => update("construction_requirements", e.target.value)} />
          </div>
          <div className="illam-form-field">
            <label htmlFor="proj-budget">Target budget (₹)</label>
            <input id="proj-budget" type="number" min="0" value={form.budget} onChange={(e) => update("budget", e.target.value)} />
          </div>
          <div className="illam-form-field">
            <label htmlFor="proj-timeline">Preferred completion timeline (months)</label>
            <input id="proj-timeline" type="number" min="1" value={form.timeline_months} onChange={(e) => update("timeline_months", e.target.value)} />
          </div>
          <div className="illam-form-field">
            <label htmlFor="proj-special">Special requirements</label>
            <textarea id="proj-special" value={form.special_requirements} onChange={(e) => update("special_requirements", e.target.value)} />
          </div>
        </div>
      )}

      {step === 3 && (
        <div className="illam-wizard-panel illam-wizard-review">
          <h3>Review</h3>
          <dl className="illam-detail-list">
            <dt>Name</dt><dd>{form.name}</dd>
            <dt>Type</dt><dd>{form.project_type}</dd>
            <dt>Location</dt><dd>{form.location}</dd>
            <dt>Plot</dt><dd>{form.plot_length_ft || "—"} x {form.plot_width_ft || "—"} ft</dd>
            <dt>Built-up</dt><dd>{form.built_up_length_ft || "—"} x {form.built_up_width_ft || "—"} ft</dd>
            <dt>Floors</dt><dd>{form.floors}</dd>
            <dt>Bedrooms</dt><dd>{form.bedrooms}</dd>
            <dt>Budget</dt><dd>₹{form.budget || "—"}</dd>
            <dt>Timeline</dt><dd>{form.timeline_months ? `${form.timeline_months} months` : "—"}</dd>
          </dl>
        </div>
      )}

      <div className="illam-wizard-actions">
        {step > 0 && <button type="button" className="illam-button illam-button--ghost" onClick={goBack}>Back</button>}
        {step < STEPS.length - 1 && <button type="button" className="illam-button illam-button--primary" onClick={goNext}>Continue</button>}
        {step === STEPS.length - 1 && (
          <button type="button" className="illam-button illam-button--primary" onClick={handleSubmit} disabled={status === "submitting"}>
            {status === "submitting" ? "Creating…" : "Create Project"}
          </button>
        )}
      </div>
    </div>
  );
}
