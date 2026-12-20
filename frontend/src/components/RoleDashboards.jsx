import React, { useEffect, useState } from "react";
import {
  engineersApi,
  labourTeamsApi,
  platformApi,
  suppliersApi,
} from "../features/resource-discovery/api/resourcesApi";
import { request } from "../features/resource-discovery/api/resourcesApi";

export function EngineerDashboard({ user }) {
  const [listings, setListings] = useState([]);
  const [requests, setRequests] = useState([]);
  const [form, setForm] = useState({
    full_name: user.full_name,
    contact_info: "",
    specialization: "Structural Engineer",
    experience_years: 5,
    city: user.city || "Chennai",
    latitude: 13.08,
    longitude: 80.27,
    portfolio_summary: "",
  });
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  async function load() {
    try {
      const [mine, reqs] = await Promise.all([
        platformApi.myListings(),
        request("/requests", { params: { as_resource_owner: true } }),
      ]);
      setListings(mine.engineers || []);
      setRequests(reqs || []);
    } catch (e) {
      setErr(e.message);
    }
  }

  useEffect(() => { load(); }, []);

  async function createProfile(e) {
    e.preventDefault();
    setErr("");
    setMsg("");
    try {
      await engineersApi.create({
        full_name: form.full_name,
        contact_info: form.contact_info,
        specialization: form.specialization,
        experience_years: Number(form.experience_years),
        portfolio_summary: form.portfolio_summary,
        location: { latitude: Number(form.latitude), longitude: Number(form.longitude), city: form.city },
      });
      setMsg("Engineer profile submitted (Pending verification by Admin).");
      await load();
    } catch (e2) {
      setErr(e2.message);
    }
  }

  async function decide(reqId, status) {
    try {
      await request(`/requests/${reqId}/status`, { method: "PATCH", body: { status } });
      await load();
    } catch (e2) {
      setErr(e2.message);
    }
  }

  return (
    <div>
      <h2>Engineer Portal</h2>
      {err && <div className="illam-alert illam-alert--error">{err}</div>}
      {msg && <div className="illam-alert" style={{ background: "#dcfce7", color: "#166534", padding: "0.6rem", borderRadius: 6, marginBottom: "0.75rem" }}>{msg}</div>}
      <div className="illam-panel">
        <h3 style={{ marginTop: 0 }}>My Engineer Profile(s) ({listings.length})</h3>
        {listings.map((e) => (
          <div key={e.engineer_id} style={{ padding: "0.5rem 0", borderBottom: "1px solid #e2e8f0" }}>
            <strong>{e.full_name}</strong> · {e.specialization} ({e.experience_years} yrs){" "}
            <span className="illam-badge-pill illam-badge-pill--info">{e.verification_status}</span>
          </div>
        ))}
        <form onSubmit={createProfile} style={{ marginTop: "1rem" }}>
          <h4>Add Engineer Profile</h4>
          <div className="illam-form-grid">
            <div className="illam-field"><label>Full Name</label><input value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} required /></div>
            <div className="illam-field"><label>Contact Phone/Email</label><input value={form.contact_info} onChange={(e) => setForm({ ...form, contact_info: e.target.value })} required /></div>
            <div className="illam-field"><label>Specialization</label>
              <select value={form.specialization} onChange={(e) => setForm({ ...form, specialization: e.target.value })}>
                <option>Civil Engineer</option><option>Structural Engineer</option><option>Architect</option><option>Site Engineer</option><option>Electrical Engineer</option><option>Plumbing Engineer</option>
              </select>
            </div>
            <div className="illam-field"><label>Experience (Years)</label><input type="number" value={form.experience_years} onChange={(e) => setForm({ ...form, experience_years: e.target.value })} /></div>
            <div className="illam-field"><label>City</label><input value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} /></div>
            <div className="illam-field"><label>Portfolio Summary</label><input value={form.portfolio_summary} onChange={(e) => setForm({ ...form, portfolio_summary: e.target.value })} /></div>
          </div>
          <button type="submit" className="illam-btn illam-btn--primary">Create Engineer Profile</button>
        </form>
      </div>
      <div className="illam-panel">
        <h3 style={{ marginTop: 0 }}>Incoming Booking Requests ({requests.length})</h3>
        {requests.length === 0 ? <p style={{ color: "#475569" }}>No incoming booking requests yet.</p> : requests.map((r) => (
          <div key={r.request_id} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "0.6rem 0", borderBottom: "1px solid #e2e8f0" }}>
            <div><strong>Stage: {r.stage}</strong> · Status: {r.status}<div style={{ fontSize: "0.82rem", color: "#475569" }}>{r.notes}</div></div>
            {r.status === "Pending" && (
              <div style={{ display: "flex", gap: "0.4rem" }}>
                <button type="button" className="illam-btn illam-btn--accent illam-btn--sm" onClick={() => decide(r.request_id, "Accepted")}>Accept</button>
                <button type="button" className="illam-btn illam-btn--danger illam-btn--sm" onClick={() => decide(r.request_id, "Rejected")}>Reject</button>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

export function LabourDashboard({ user }) {
  const [listings, setListings] = useState([]);
  const [requests, setRequests] = useState([]);
  const [form, setForm] = useState({ team_name: "", labour_head_name: user.full_name, contact_info: "", team_size: 8, experience_years: 6, city: user.city || "Chennai", skill: "Mason" });
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  async function load() {
    try {
      const [mine, reqs] = await Promise.all([
        platformApi.myListings(),
        request("/requests", { params: { as_resource_owner: true } }),
      ]);
      setListings(mine.labour_teams || []);
      setRequests(reqs || []);
    } catch (e) { setErr(e.message); }
  }
  useEffect(() => { load(); }, []);

  async function createTeam(e) {
    e.preventDefault();
    setErr(""); setMsg("");
    try {
      await labourTeamsApi.create({
        team_name: form.team_name,
        labour_head_name: form.labour_head_name,
        contact_info: form.contact_info,
        team_size: Number(form.team_size),
        experience_years: Number(form.experience_years),
        skills: [form.skill],
        location: { latitude: 13.08, longitude: 80.27, city: form.city },
      });
      setMsg("Labour/Contractor team created (Pending admin verification).");
      await load();
    } catch (e2) { setErr(e2.message); }
  }

  return (
    <div>
      <h2>Labour & Contractor Portal</h2>
      {err && <div className="illam-alert illam-alert--error">{err}</div>}
      {msg && <div className="illam-alert" style={{ background: "#dcfce7", color: "#166534", padding: "0.6rem", borderRadius: 6, marginBottom: "0.75rem" }}>{msg}</div>}
      <div className="illam-panel">
        <h3 style={{ marginTop: 0 }}>My Teams ({listings.length})</h3>
        {listings.map((t) => (
          <div key={t.team_id} style={{ padding: "0.5rem 0", borderBottom: "1px solid #e2e8f0" }}>
            <strong>{t.team_name}</strong> ({t.team_size} workers) <span className="illam-badge-pill illam-badge-pill--info">{t.verification_status}</span>
          </div>
        ))}
        <form onSubmit={createTeam} style={{ marginTop: "1rem" }}>
          <div className="illam-form-grid">
            <div className="illam-field"><label>Team Name</label><input value={form.team_name} onChange={(e) => setForm({ ...form, team_name: e.target.value })} required /></div>
            <div className="illam-field"><label>Labour Head Name</label><input value={form.labour_head_name} onChange={(e) => setForm({ ...form, labour_head_name: e.target.value })} required /></div>
            <div className="illam-field"><label>Contact</label><input value={form.contact_info} onChange={(e) => setForm({ ...form, contact_info: e.target.value })} required /></div>
            <div className="illam-field"><label>Primary Skill</label>
              <select value={form.skill} onChange={(e) => setForm({ ...form, skill: e.target.value })}>
                <option>Mason</option><option>Carpenter</option><option>Electrician</option><option>Plumber</option><option>Painter</option><option>Steel worker</option><option>Tile worker</option><option>General labour</option>
              </select>
            </div>
            <div className="illam-field"><label>Team Size</label><input type="number" value={form.team_size} onChange={(e) => setForm({ ...form, team_size: e.target.value })} /></div>
            <div className="illam-field"><label>City</label><input value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} /></div>
          </div>
          <button type="submit" className="illam-btn illam-btn--primary">Register Labour Team</button>
        </form>
      </div>
      <div className="illam-panel">
        <h3 style={{ marginTop: 0 }}>Incoming Team Requests ({requests.length})</h3>
        {requests.length === 0 ? <p style={{ color: "#475569" }}>No requests yet.</p> : requests.map((r) => (
          <div key={r.request_id} style={{ padding: "0.5rem 0", borderBottom: "1px solid #e2e8f0" }}>
            <strong>{r.stage}</strong> · {r.status}
          </div>
        ))}
      </div>
    </div>
  );
}

export function SupplierDashboard({ user }) {
  const [listings, setListings] = useState([]);
  const [orders, setOrders] = useState([]);
  const [form, setForm] = useState({ business_name: "", contact_info: "", city: user.city || "Chennai", category: "Cement", product_name: "", unit: "bag", price: 380 });
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  async function load() {
    try {
      const [mine, ords] = await Promise.all([
        platformApi.myListings(),
        platformApi.listOrders({ as_supplier: true }),
      ]);
      setListings(mine.suppliers || []);
      setOrders(ords || []);
    } catch (e) { setErr(e.message); }
  }
  useEffect(() => { load(); }, []);

  async function createSupplier(e) {
    e.preventDefault();
    setErr(""); setMsg("");
    try {
      await suppliersApi.create({
        business_name: form.business_name,
        contact_info: form.contact_info,
        location: { latitude: 13.08, longitude: 80.27, city: form.city },
        materials: [{ category: form.category, product_name: form.product_name, unit: form.unit, price: Number(form.price), delivery_available: true }],
      });
      setMsg("Supplier profile created (Pending admin verification).");
      await load();
    } catch (e2) { setErr(e2.message); }
  }

  return (
    <div>
      <h2>Material Supplier Portal</h2>
      {err && <div className="illam-alert illam-alert--error">{err}</div>}
      {msg && <div className="illam-alert" style={{ background: "#dcfce7", color: "#166534", padding: "0.6rem", borderRadius: 6, marginBottom: "0.75rem" }}>{msg}</div>}
      <div className="illam-panel">
        <h3 style={{ marginTop: 0 }}>My Supplier Profiles ({listings.length})</h3>
        {listings.map((s) => (
          <div key={s.supplier_id} style={{ padding: "0.5rem 0", borderBottom: "1px solid #e2e8f0" }}>
            <strong>{s.business_name}</strong> ({s.materials?.length || 0} materials) <span className="illam-badge-pill illam-badge-pill--info">{s.verification_status}</span>
          </div>
        ))}
        <form onSubmit={createSupplier} style={{ marginTop: "1rem" }}>
          <div className="illam-form-grid">
            <div className="illam-field"><label>Business Name</label><input value={form.business_name} onChange={(e) => setForm({ ...form, business_name: e.target.value })} required /></div>
            <div className="illam-field"><label>Contact</label><input value={form.contact_info} onChange={(e) => setForm({ ...form, contact_info: e.target.value })} required /></div>
            <div className="illam-field"><label>Category</label>
              <select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
                <option>Cement</option><option>Steel</option><option>Bricks</option><option>Blocks</option><option>Sand</option><option>Aggregates</option><option>Tiles</option><option>Paint</option><option>Electrical materials</option><option>Plumbing materials</option>
              </select>
            </div>
            <div className="illam-field"><label>Product Name</label><input value={form.product_name} onChange={(e) => setForm({ ...form, product_name: e.target.value })} required /></div>
            <div className="illam-field"><label>Unit</label><input value={form.unit} onChange={(e) => setForm({ ...form, unit: e.target.value })} required /></div>
            <div className="illam-field"><label>Price (₹)</label><input type="number" value={form.price} onChange={(e) => setForm({ ...form, price: e.target.value })} required /></div>
          </div>
          <button type="submit" className="illam-btn illam-btn--primary">Create Supplier Listing</button>
        </form>
      </div>
      <div className="illam-panel">
        <h3 style={{ marginTop: 0 }}>Incoming Material Orders ({orders.length})</h3>
        {orders.length === 0 ? <p style={{ color: "#475569" }}>No orders yet.</p> : orders.map((o) => (
          <div key={o.order_id} style={{ padding: "0.5rem 0", borderBottom: "1px solid #e2e8f0" }}>
            <strong>{o.material_name}</strong> · {o.quantity} {o.unit} · {o.status}
          </div>
        ))}
      </div>
    </div>
  );
}

export function AdminDashboard() {
  const [overview, setOverview] = useState(null);
  const [err, setErr] = useState("");

  async function load() {
    try {
      setOverview(await platformApi.adminOverview());
    } catch (e) { setErr(e.message); }
  }
  useEffect(() => { load(); }, []);

  async function verify(type, id, status) {
    try {
      if (type === "supplier") await suppliersApi.verify(id, status);
      if (type === "engineer") await engineersApi.verify(id, status);
      if (type === "labour_team") await labourTeamsApi.verify(id, status);
      await load();
    } catch (e) { setErr(e.message); }
  }

  if (err) return <div className="illam-alert illam-alert--error">{err}</div>;
  if (!overview) return <div className="illam-panel">Loading admin overview…</div>;

  return (
    <div>
      <h2>Admin Control Panel</h2>
      <div className="illam-grid-3" style={{ marginBottom: "1rem" }}>
        {Object.entries(overview.counts).map(([k, v]) => (
          <div key={k} className="illam-panel" style={{ marginBottom: 0 }}>
            <div style={{ textTransform: "capitalize", fontSize: "0.84rem", color: "#475569" }}>{k.replace("_", " ")}</div>
            <div className="illam-kpi">{v}</div>
          </div>
        ))}
      </div>
      {["suppliers", "engineers", "labour_teams"].map((group) => (
        <div key={group} className="illam-panel">
          <h3 style={{ marginTop: 0, textTransform: "capitalize" }}>{group.replace("_", " ")} Verification Queue</h3>
          {(overview.pending_verifications[group] || []).map((item) => (
            <div key={item.id} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "0.5rem 0", borderBottom: "1px solid #e2e8f0" }}>
              <div><strong>{item.name}</strong> · <span className="illam-badge-pill illam-badge-pill--info">{item.status}</span></div>
              <div style={{ display: "flex", gap: "0.4rem" }}>
                <button type="button" className="illam-btn illam-btn--accent illam-btn--sm" onClick={() => verify(group === "suppliers" ? "supplier" : group === "engineers" ? "engineer" : "labour_team", item.id, "Verified")}>Verify</button>
                <button type="button" className="illam-btn illam-btn--danger illam-btn--sm" onClick={() => verify(group === "suppliers" ? "supplier" : group === "engineers" ? "engineer" : "labour_team", item.id, "Rejected")}>Reject</button>
              </div>
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}
