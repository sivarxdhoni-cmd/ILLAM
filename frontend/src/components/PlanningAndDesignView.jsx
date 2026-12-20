import React, { useEffect, useState } from "react";
import { platformApi } from "../features/resource-discovery/api/resourcesApi";
import { House3DViewer } from "./House3DViewer";

export function PlanningAndDesignView({ activeProject }) {
  const [form, setForm] = useState({
    land_area: 1500,
    land_unit: "sqft",
    plot_length_ft: 50,
    plot_width_ft: 30,
    plot_shape: "Rectangular",
    location: activeProject?.location || "Chennai",
    budget: activeProject?.budget || 3500000,
    floors: activeProject?.dimensions?.floors || 2,
    bedrooms: activeProject?.bedrooms || 3,
    bathrooms: 3,
    has_kitchen: true,
    has_parking: true,
    has_balcony: true,
    style: "Contemporary",
  });
  const [evalResult, setEvalResult] = useState(null);
  const [designs, setDesigns] = useState([]);
  const [selectedDesign, setSelectedDesign] = useState(null);
  const [customColors, setCustomColors] = useState({ wall_color: "#fffdf9", accent_color: "#1e3a5f", roof_type: "Flat Parapet" });
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function loadDesigns() {
    if (!activeProject?.project_id) {
      setDesigns([]);
      return;
    }
    try {
      const data = await platformApi.listDesigns(activeProject.project_id);
      setDesigns(data);
      if (data.length > 0 && !selectedDesign) {
        setSelectedDesign(data[0]);
      }
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    setSelectedDesign(null);
    loadDesigns();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeProject?.project_id]);

  async function handleEvaluate(e) {
    e.preventDefault();
    setError("");
    setMsg("");
    setBusy(true);
    try {
      const res = await platformApi.evaluatePlan({
        ...form,
        land_area: Number(form.land_area) || undefined,
        plot_length_ft: Number(form.plot_length_ft) || undefined,
        plot_width_ft: Number(form.plot_width_ft) || undefined,
        budget: Number(form.budget),
        floors: Number(form.floors),
        bedrooms: Number(form.bedrooms),
        bathrooms: Number(form.bathrooms),
      });
      setEvalResult(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function saveAlternativeAsDesign(alt) {
    if (!activeProject?.project_id) {
      setError("Please select or create a project in 'My Projects' first to save a design.");
      return;
    }
    setError("");
    setMsg("");
    try {
      const created = await platformApi.createDesign(activeProject.project_id, {
        title: `${alt.title} (${alt.tier})`,
        style: alt.style,
        land_area_sqft: alt.land_area_sqft,
        built_up_sqft: alt.built_up_sqft,
        floors: alt.floors,
        bedrooms: alt.bedrooms,
        bathrooms: alt.bathrooms,
        parking: alt.parking,
        balcony: alt.balcony,
        layout: alt.layout,
        exterior: alt.exterior,
        estimated_cost: alt.estimated_cost,
        revision_note: `Generated from ILLAM planning engine (${alt.tier})`,
      });
      setMsg(`Saved "${created.title}" as version v${created.version_number}.`);
      setSelectedDesign(created);
      await loadDesigns();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleCreateRevision() {
    if (!selectedDesign || !activeProject?.project_id) return;
    setError("");
    setMsg("");
    try {
      const rev = await platformApi.createDesign(activeProject.project_id, {
        title: `${selectedDesign.title} (Rev)`,
        style: selectedDesign.style,
        land_area_sqft: selectedDesign.land_area_sqft,
        built_up_sqft: selectedDesign.built_up_sqft,
        floors: selectedDesign.floors,
        bedrooms: selectedDesign.bedrooms,
        bathrooms: selectedDesign.bathrooms,
        parking: selectedDesign.parking,
        balcony: selectedDesign.balcony,
        layout: selectedDesign.layout,
        exterior: { ...selectedDesign.exterior, ...customColors },
        estimated_cost: selectedDesign.estimated_cost,
        parent_version_id: selectedDesign.design_id,
        revision_note: `Exterior updated (wall ${customColors.wall_color}, accent ${customColors.accent_color}, roof ${customColors.roof_type})`,
      });
      setMsg(`Created new Draft revision v${rev.version_number}.`);
      setSelectedDesign(rev);
      await loadDesigns();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleApprove(designId) {
    setError("");
    setMsg("");
    try {
      const updated = await platformApi.approveDesign(designId);
      setMsg(`Design v${updated.version_number} approved and locked as immutable reference.`);
      setSelectedDesign(updated);
      await loadDesigns();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleFavorite(designId) {
    try {
      const updated = await platformApi.toggleFavoriteDesign(designId);
      setSelectedDesign(updated);
      await loadDesigns();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div>
      <div className="illam-panel">
        <h2 style={{ marginTop: 0 }}>House Planning & Cost Estimator</h2>
        <p style={{ color: "#475569", marginTop: 0 }}>
          Enter land details (in cents or sq.ft), budget, and room needs to generate conceptual house planning alternatives.
        </p>
        {error && <div className="illam-alert illam-alert--error">{error}</div>}
        {msg && <div className="illam-alert" style={{ background: "#dcfce7", color: "#166534", padding: "0.6rem 0.85rem", borderRadius: 6, marginBottom: "0.75rem" }}>{msg}</div>}

        <form onSubmit={handleEvaluate}>
          <div className="illam-form-grid">
            <div className="illam-field">
              <label>Land Area</label>
              <input type="number" value={form.land_area} onChange={(e) => setForm({ ...form, land_area: e.target.value })} />
            </div>
            <div className="illam-field">
              <label>Unit</label>
              <select value={form.land_unit} onChange={(e) => setForm({ ...form, land_unit: e.target.value })}>
                <option value="sqft">Sq.ft</option>
                <option value="cents">Cents (1 cent = 435.6 sq.ft)</option>
              </select>
            </div>
            <div className="illam-field">
              <label>Plot Length (ft)</label>
              <input type="number" value={form.plot_length_ft} onChange={(e) => setForm({ ...form, plot_length_ft: e.target.value })} />
            </div>
            <div className="illam-field">
              <label>Plot Width (ft)</label>
              <input type="number" value={form.plot_width_ft} onChange={(e) => setForm({ ...form, plot_width_ft: e.target.value })} />
            </div>
            <div className="illam-field">
              <label>Budget (₹)</label>
              <input type="number" value={form.budget} onChange={(e) => setForm({ ...form, budget: e.target.value })} required />
            </div>
            <div className="illam-field">
              <label>Floors</label>
              <input type="number" min="1" max="5" value={form.floors} onChange={(e) => setForm({ ...form, floors: e.target.value })} />
            </div>
            <div className="illam-field">
              <label>Bedrooms</label>
              <input type="number" min="1" max="10" value={form.bedrooms} onChange={(e) => setForm({ ...form, bedrooms: e.target.value })} />
            </div>
            <div className="illam-field">
              <label>Bathrooms</label>
              <input type="number" min="1" max="10" value={form.bathrooms} onChange={(e) => setForm({ ...form, bathrooms: e.target.value })} />
            </div>
            <div className="illam-field">
              <label>Architectural Style</label>
              <select value={form.style} onChange={(e) => setForm({ ...form, style: e.target.value })}>
                <option value="Contemporary">Contemporary</option>
                <option value="Traditional Tamil">Traditional Tamil</option>
                <option value="Kerala Sloped">Kerala Sloped</option>
                <option value="Modern Minimalist">Modern Minimalist</option>
              </select>
            </div>
          </div>
          <div style={{ display: "flex", gap: "1rem", flexWrap: "wrap", margin: "0.5rem 0 1rem" }}>
            <label><input type="checkbox" checked={form.has_kitchen} onChange={(e) => setForm({ ...form, has_kitchen: e.target.checked })} /> Kitchen</label>
            <label><input type="checkbox" checked={form.has_parking} onChange={(e) => setForm({ ...form, has_parking: e.target.checked })} /> Parking</label>
            <label><input type="checkbox" checked={form.has_balcony} onChange={(e) => setForm({ ...form, has_balcony: e.target.checked })} /> Balcony</label>
          </div>
          <button type="submit" className="illam-btn illam-btn--primary" disabled={busy}>
            {busy ? "Evaluating…" : "Generate Conceptual Alternatives"}
          </button>
        </form>
      </div>

      {evalResult && (
        <div className="illam-panel">
          <h3 style={{ marginTop: 0 }}>Conceptual Design Alternatives</h3>
          <div className="illam-disclaimer">{evalResult.disclaimer}</div>
          <div className="illam-grid-3">
            {evalResult.alternatives.map((alt) => (
              <div key={alt.option_id} className="illam-panel" style={{ marginBottom: 0 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <strong>{alt.title}</strong>
                  <span className={`illam-badge-pill ${alt.budget_fit === "Within Budget" ? "illam-badge-pill--ok" : "illam-badge-pill--warn"}`}>
                    {alt.budget_fit}
                  </span>
                </div>
                <p style={{ fontSize: "0.83rem", color: "#475569" }}>{alt.style} · {alt.tier}</p>
                <div className="illam-kpi">₹{alt.estimated_cost.toLocaleString()}</div>
                <p style={{ fontSize: "0.82rem", margin: "0.25rem 0" }}>
                  Built-up: <strong>{alt.built_up_sqft} sq.ft</strong> ({alt.built_up_width_ft}×{alt.built_up_length_ft} ft × {alt.floors}F)
                </p>
                <p style={{ fontSize: "0.82rem", margin: "0.25rem 0" }}>
                  Materials ~₹{alt.material_cost_estimate.toLocaleString()} · Labour ~₹{alt.labour_cost_estimate.toLocaleString()}
                </p>
                <House3DViewer design={alt} compact />
                <button
                  type="button"
                  className="illam-btn illam-btn--accent"
                  style={{ width: "100%", marginTop: "0.65rem" }}
                  onClick={() => saveAlternativeAsDesign(alt)}
                >
                  Save to Project & Customize
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="illam-panel">
        <h3 style={{ marginTop: 0 }}>
          3D Design Gallery & Version Approval {activeProject ? `— ${activeProject.name}` : ""}
        </h3>
        {!activeProject && (
          <p style={{ color: "#475569" }}>Select a project in <strong>My Projects</strong> to view saved 3D designs and approve versions.</p>
        )}
        {activeProject && designs.length === 0 && (
          <p style={{ color: "#475569" }}>No saved designs yet. Generate alternatives above and click “Save to Project”.</p>
        )}
        {designs.length > 0 && (
          <div className="illam-grid-2">
            <div>
              {designs.map((d) => (
                <div
                  key={d.design_id}
                  onClick={() => {
                    setSelectedDesign(d);
                    setCustomColors({
                      wall_color: d.exterior?.wall_color || "#fffdf9",
                      accent_color: d.exterior?.accent_color || "#1e3a5f",
                      roof_type: d.exterior?.roof_type || "Flat Parapet",
                    });
                  }}
                  style={{
                    border: selectedDesign?.design_id === d.design_id ? "2px solid #1e3a5f" : "1px solid #e2e8f0",
                    borderRadius: 8,
                    padding: "0.75rem",
                    marginBottom: "0.55rem",
                    cursor: "pointer",
                  }}
                >
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                    <strong>v{d.version_number} · {d.title} {d.is_favorite ? "★" : ""}</strong>
                    <span className={`illam-badge-pill ${d.status === "Approved" ? "illam-badge-pill--ok" : d.status === "Superseded" ? "illam-badge-pill--warn" : "illam-badge-pill--info"}`}>
                      {d.status}
                    </span>
                  </div>
                  <div style={{ fontSize: "0.82rem", color: "#475569", marginTop: "0.2rem" }}>
                    {d.style} · {d.built_up_sqft || "—"} sq.ft · ₹{d.estimated_cost?.toLocaleString() ?? "—"}
                  </div>
                  {d.approved_at && (
                    <div style={{ fontSize: "0.76rem", color: "#166534" }}>Approved on {new Date(d.approved_at).toLocaleString()}</div>
                  )}
                </div>
              ))}
            </div>

            {selectedDesign && (
              <div>
                <House3DViewer design={{ ...selectedDesign, exterior: { ...selectedDesign.exterior, ...customColors } }} />
                <div className="illam-form-grid" style={{ marginTop: "0.75rem" }}>
                  <div className="illam-field">
                    <label>Wall Color</label>
                    <input type="color" value={customColors.wall_color} onChange={(e) => setCustomColors({ ...customColors, wall_color: e.target.value })} />
                  </div>
                  <div className="illam-field">
                    <label>Accent / Trim Color</label>
                    <input type="color" value={customColors.accent_color} onChange={(e) => setCustomColors({ ...customColors, accent_color: e.target.value })} />
                  </div>
                  <div className="illam-field">
                    <label>Roof Style</label>
                    <select value={customColors.roof_type} onChange={(e) => setCustomColors({ ...customColors, roof_type: e.target.value })}>
                      <option value="Flat Parapet">Flat Parapet</option>
                      <option value="Sloped Tile">Sloped Tile</option>
                    </select>
                  </div>
                </div>
                <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", marginTop: "0.5rem" }}>
                  <button type="button" className="illam-btn illam-btn--secondary" onClick={handleCreateRevision}>
                    Save New Revision Version
                  </button>
                  <button type="button" className="illam-btn illam-btn--secondary" onClick={() => handleFavorite(selectedDesign.design_id)}>
                    {selectedDesign.is_favorite ? "Unfavorite" : "Save Favorite"}
                  </button>
                  {selectedDesign.status !== "Approved" && (
                    <button type="button" className="illam-btn illam-btn--accent" onClick={() => handleApprove(selectedDesign.design_id)}>
                      Approve Final Design (Lock Version)
                    </button>
                  )}
                </div>
                {selectedDesign.status === "Approved" && (
                  <p style={{ fontSize: "0.8rem", color: "#166534", marginTop: "0.45rem" }}>
                    This version is immutable. Editing colors and clicking “Save New Revision Version” creates a new Draft requiring fresh approval.
                  </p>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
