import React, { useEffect, useState } from "react";
import { platformApi } from "../features/resource-discovery/api/resourcesApi";

export function ProgressAndOrdersView({ activeProject }) {
  const [progressList, setProgressList] = useState([]);
  const [budget, setBudget] = useState(null);
  const [orders, setOrders] = useState([]);
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");
  const [form, setForm] = useState({
    summary: "",
    completed_activities: "",
    pending_activities: "",
    labour_count: 4,
    materials_used: "",
    daily_expense: 0,
    design_deviation_notes: "",
    measured_value: "",
    is_significant_deviation: false,
    photo_url: "",
  });

  async function loadAll() {
    if (!activeProject?.project_id) return;
    try {
      const [p, b, o] = await Promise.all([
        platformApi.listProgress(activeProject.project_id),
        platformApi.getBudget(activeProject.project_id),
        platformApi.listOrders({ project_id: activeProject.project_id }),
      ]);
      setProgressList(p);
      setBudget(b);
      setOrders(o);
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeProject?.project_id]);

  async function handlePhotoUpload(e) {
    const file = e.target.files?.[0];
    if (!file || !activeProject?.project_id) return;
    setError("");
    const reader = new FileReader();
    reader.onload = async () => {
      try {
        const res = await platformApi.uploadProgressPhoto(activeProject.project_id, {
          content_type: file.type,
          data_base64: reader.result,
        });
        setForm((prev) => ({ ...prev, photo_url: res.photo_url }));
        setMsg("Photo uploaded securely.");
      } catch (err) {
        setError(err.message);
      }
    };
    reader.readAsDataURL(file);
  }

  async function handleSubmitProgress(e) {
    e.preventDefault();
    if (!activeProject?.project_id) return;
    setError("");
    setMsg("");
    try {
      await platformApi.addProgress(activeProject.project_id, {
        ...form,
        labour_count: Number(form.labour_count) || 0,
        daily_expense: Number(form.daily_expense) || 0,
        photo_url: form.photo_url || null,
      });
      setForm({
        summary: "",
        completed_activities: "",
        pending_activities: "",
        labour_count: 4,
        materials_used: "",
        daily_expense: 0,
        design_deviation_notes: "",
        measured_value: "",
        is_significant_deviation: false,
        photo_url: "",
      });
      setMsg("Daily progress update recorded.");
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  if (!activeProject) {
    return (
      <div className="illam-panel">
        <h2>Daily Construction Progress & Budget</h2>
        <p style={{ color: "#475569" }}>Select a project in <strong>My Projects</strong> first to record site progress, upload photos, and track expenses.</p>
      </div>
    );
  }

  return (
    <div>
      {error && <div className="illam-alert illam-alert--error">{error}</div>}
      {msg && <div className="illam-alert" style={{ background: "#dcfce7", color: "#166534", padding: "0.6rem 0.85rem", borderRadius: 6, marginBottom: "0.75rem" }}>{msg}</div>}

      {budget && (
        <div className="illam-panel">
          <h2 style={{ marginTop: 0 }}>Budget Tracking — {activeProject.name}</h2>
          <div className="illam-grid-3">
            <div><span style={{ color: "#475569", fontSize: "0.84rem" }}>Target Budget</span><div className="illam-kpi">₹{budget.target_budget.toLocaleString()}</div></div>
            <div><span style={{ color: "#475569", fontSize: "0.84rem" }}>Total Spent</span><div className="illam-kpi">₹{budget.total_spent.toLocaleString()}</div></div>
            <div><span style={{ color: "#475569", fontSize: "0.84rem" }}>Remaining</span><div className="illam-kpi" style={{ color: budget.remaining_budget < 0 ? "#b91c1c" : "#15803d" }}>₹{budget.remaining_budget.toLocaleString()}</div></div>
          </div>
          <div className="illam-progress-bar" style={{ marginTop: "0.75rem" }}>
            <div style={{ width: `${Math.min(100, budget.utilization_percent)}%`, background: budget.utilization_percent > 100 ? "#b91c1c" : "#0f766e" }} />
          </div>
          <p style={{ fontSize: "0.82rem", color: "#475569", marginBottom: 0 }}>{budget.utilization_percent}% of target budget utilized</p>
        </div>
      )}

      <div className="illam-panel">
        <h3 style={{ marginTop: 0 }}>Log Daily Site Update (Design vs Actual)</h3>
        <form onSubmit={handleSubmitProgress}>
          <div className="illam-form-grid">
            <div className="illam-field">
              <label>Summary *</label>
              <input value={form.summary} onChange={(e) => setForm({ ...form, summary: e.target.value })} required placeholder="e.g. Ground floor slab shuttering completed" />
            </div>
            <div className="illam-field">
              <label>Labour Count</label>
              <input type="number" min="0" value={form.labour_count} onChange={(e) => setForm({ ...form, labour_count: e.target.value })} />
            </div>
            <div className="illam-field">
              <label>Daily Expense (₹)</label>
              <input type="number" min="0" value={form.daily_expense} onChange={(e) => setForm({ ...form, daily_expense: e.target.value })} />
            </div>
            <div className="illam-field">
              <label>Materials Used</label>
              <input value={form.materials_used} onChange={(e) => setForm({ ...form, materials_used: e.target.value })} placeholder="e.g. 20 bags cement, 1.2T steel" />
            </div>
            <div className="illam-field">
              <label>Completed Activities</label>
              <input value={form.completed_activities} onChange={(e) => setForm({ ...form, completed_activities: e.target.value })} />
            </div>
            <div className="illam-field">
              <label>Pending Activities</label>
              <input value={form.pending_activities} onChange={(e) => setForm({ ...form, pending_activities: e.target.value })} />
            </div>
            <div className="illam-field">
              <label>Engineer Measurement / Verification</label>
              <input value={form.measured_value} onChange={(e) => setForm({ ...form, measured_value: e.target.value })} placeholder="e.g. Slab thickness 125mm verified" />
            </div>
            <div className="illam-field">
              <label>Design Deviation Notes</label>
              <input value={form.design_deviation_notes} onChange={(e) => setForm({ ...form, design_deviation_notes: e.target.value })} />
            </div>
          </div>
          <div style={{ display: "flex", gap: "1rem", alignItems: "center", flexWrap: "wrap", margin: "0.5rem 0 0.85rem" }}>
            <label style={{ fontSize: "0.84rem" }}>
              Site Photo (JPG/PNG/WebP): <input type="file" accept="image/jpeg,image/png,image/webp" onChange={handlePhotoUpload} />
            </label>
            <label style={{ fontSize: "0.84rem" }}>
              <input type="checkbox" checked={form.is_significant_deviation} onChange={(e) => setForm({ ...form, is_significant_deviation: e.target.checked })} /> Flag significant deviation from approved design
            </label>
          </div>
          <button type="submit" className="illam-btn illam-btn--primary">Submit Daily Update</button>
        </form>
      </div>

      <div className="illam-panel">
        <h3 style={{ marginTop: 0 }}>Progress Timeline ({progressList.length})</h3>
        {progressList.length === 0 ? (
          <p style={{ color: "#475569" }}>No daily updates logged yet.</p>
        ) : (
          progressList.map((item) => (
            <div key={item.update_id} style={{ borderBottom: "1px solid #e2e8f0", padding: "0.75rem 0" }}>
              <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "0.4rem" }}>
                <strong>{item.report_date} — {item.summary}</strong>
                <div>
                  {item.is_significant_deviation && <span className="illam-badge-pill illam-badge-pill--err">Deviation Alert</span>}{" "}
                  {item.engineer_verified && <span className="illam-badge-pill illam-badge-pill--ok">Engineer Verified</span>}
                </div>
              </div>
              <p style={{ fontSize: "0.83rem", color: "#475569", margin: "0.25rem 0" }}>
                Labour: {item.labour_count} · Expense: ₹{Number(item.daily_expense || 0).toLocaleString()} · Role: {item.author_role}
              </p>
              {item.measured_value && <p style={{ fontSize: "0.83rem", margin: "0.2rem 0" }}><strong>Measured:</strong> {item.measured_value}</p>}
              {item.design_deviation_notes && <p style={{ fontSize: "0.83rem", color: "#991b1b", margin: "0.2rem 0" }}><strong>Deviation:</strong> {item.design_deviation_notes}</p>}
              {item.photo_url && <img src={item.photo_url} alt="Site progress" className="illam-photo-thumb" />}
            </div>
          ))
        )}
      </div>

      <div className="illam-panel">
        <h3 style={{ marginTop: 0 }}>Material Orders ({orders.length})</h3>
        {orders.length === 0 ? (
          <p style={{ color: "#475569" }}>No material orders for this project yet.</p>
        ) : (
          <div className="illam-table-wrap">
            <table className="illam-data-table">
              <thead><tr><th>Material</th><th>Qty</th><th>Est. Total</th><th>Referral Fee</th><th>Status</th></tr></thead>
              <tbody>
                {orders.map((o) => (
                  <tr key={o.order_id}>
                    <td>{o.material_name}</td>
                    <td>{o.quantity} {o.unit}</td>
                    <td>{o.estimated_total != null ? `₹${o.estimated_total.toLocaleString()}` : "Awaiting quote"}</td>
                    <td>{o.referral_fee_pct}% (₹{Number(o.referral_fee_amount || 0).toLocaleString()})</td>
                    <td><span className="illam-badge-pill illam-badge-pill--info">{o.status}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
