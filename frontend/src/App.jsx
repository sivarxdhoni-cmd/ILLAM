import React, { useEffect, useState } from "react";
import { CustomerProjectApp } from "./features/customer-project/CustomerProjectApp";
import { ResourceDiscoveryApp } from "./features/resource-discovery/ResourceDiscoveryApp";
import { projectsApi } from "./features/customer-project/api/projectsApi";
import { authApi, getAuthToken, setAuthToken } from "./features/resource-discovery/api/resourcesApi";
import { PlanningAndDesignView } from "./components/PlanningAndDesignView";
import { ProgressAndOrdersView } from "./components/ProgressAndOrdersView";
import { AiAssistantPanel } from "./components/AiAssistantPanel";
import {
  AdminDashboard,
  EngineerDashboard,
  LabourDashboard,
  SupplierDashboard,
} from "./components/RoleDashboards";

function AuthScreen({ onAuthenticated }) {
  const [mode, setMode] = useState("login");
  const [form, setForm] = useState({
    email: "",
    password: "",
    full_name: "",
    role: "customer",
    phone: "",
    city: "",
  });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const res =
        mode === "login"
          ? await authApi.login({ email: form.email, password: form.password })
          : await authApi.register(form);
      setAuthToken(res.access_token);
      onAuthenticated(res.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="illam-auth-wrap">
      <h1 style={{ marginTop: 0, color: "#1e3a5f", textAlign: "center" }}>ILLAM</h1>
      <p style={{ textAlign: "center", color: "#475569", marginTop: "-0.5rem", marginBottom: "1.25rem", fontSize: "0.9rem" }}>
        Construction Planning, 3D Design & Site Management Platform
      </p>
      <div className="illam-auth-tabs">
        <button type="button" className={mode === "login" ? "active" : ""} onClick={() => setMode("login")}>
          Sign In
        </button>
        <button type="button" className={mode === "register" ? "active" : ""} onClick={() => setMode("register")}>
          Create Account
        </button>
      </div>
      {error && <div className="illam-alert illam-alert--error">{error}</div>}
      <form onSubmit={handleSubmit}>
        {mode === "register" && (
          <>
            <div className="illam-field">
              <label>Full Name</label>
              <input value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} required />
            </div>
            <div className="illam-field">
              <label>Role</label>
              <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
                <option value="customer">Customer / Homeowner</option>
                <option value="engineer">Engineer / Architect</option>
                <option value="labour">Labour Head / Contractor</option>
                <option value="supplier">Material Supplier</option>
              </select>
            </div>
            <div className="illam-form-grid">
              <div className="illam-field">
                <label>Phone</label>
                <input value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
              </div>
              <div className="illam-field">
                <label>City</label>
                <input value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} />
              </div>
            </div>
          </>
        )}
        <div className="illam-field">
          <label>Email</label>
          <input type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required />
        </div>
        <div className="illam-field">
          <label>Password</label>
          <input type="password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} required minLength={6} />
        </div>
        <button type="submit" className="illam-btn illam-btn--primary" style={{ width: "100%" }} disabled={busy}>
          {busy ? "Please wait…" : mode === "login" ? "Sign In" : "Create Account"}
        </button>
      </form>
    </div>
  );
}

export default function App() {
  const [user, setUser] = useState(null);
  const [checking, setChecking] = useState(true);
  const [tab, setTab] = useState("projects");
  const [projects, setProjects] = useState([]);
  const [activeProjectId, setActiveProjectId] = useState("");

  useEffect(() => {
    const token = getAuthToken();
    if (!token) {
      setChecking(false);
      return;
    }
    authApi
      .me()
      .then((u) => {
        setUser(u);
        setTab(u.role === "customer" ? "projects" : "portal");
      })
      .catch(() => setAuthToken(""))
      .finally(() => setChecking(false));
  }, []);

  useEffect(() => {
    if (!user || user.role !== "customer") return;
    projectsApi
      .list()
      .then((list) => {
        setProjects(list || []);
        if (list?.length && !activeProjectId) {
          setActiveProjectId(list[0].project_id);
        }
      })
      .catch(() => {});
  }, [user, tab, activeProjectId]);

  function handleLogout() {
    setAuthToken("");
    setUser(null);
    setProjects([]);
    setActiveProjectId("");
  }

  if (checking) {
    return <div style={{ padding: "3rem", textAlign: "center" }}>Loading ILLAM…</div>;
  }

  if (!user) {
    return (
      <AuthScreen
        onAuthenticated={(u) => {
          setUser(u);
          setTab(u.role === "customer" ? "projects" : "portal");
        }}
      />
    );
  }

  const activeProject = projects.find((p) => p.project_id === activeProjectId) || null;
  const projectForDiscovery = activeProject
    ? { ...activeProject, id: activeProject.project_id, budget: { max: activeProject.budget } }
    : undefined;

  return (
    <div className="illam-shell">
      <header className="illam-topbar">
        <div className="illam-brand">
          ILLAM <span className="illam-brand__tag">{user.role}</span>
        </div>

        <nav className="illam-nav">
          {user.role === "customer" && (
            <>
              <button type="button" className={tab === "projects" ? "active" : ""} onClick={() => setTab("projects")}>My Projects</button>
              <button type="button" className={tab === "planning" ? "active" : ""} onClick={() => setTab("planning")}>Planning & 3D</button>
              <button type="button" className={tab === "resources" ? "active" : ""} onClick={() => setTab("resources")}>Find Resources</button>
              <button type="button" className={tab === "progress" ? "active" : ""} onClick={() => setTab("progress")}>Progress & Budget</button>
              <button type="button" className={tab === "ai" ? "active" : ""} onClick={() => setTab("ai")}>AI Assistant</button>
            </>
          )}
          {user.role !== "customer" && (
            <>
              <button type="button" className={tab === "portal" ? "active" : ""} onClick={() => setTab("portal")}>My Portal</button>
              <button type="button" className={tab === "resources" ? "active" : ""} onClick={() => setTab("resources")}>Marketplace</button>
            </>
          )}
        </nav>

        <div className="illam-user-pill">
          <span>{user.full_name}</span>
          <button type="button" className="illam-btn illam-btn--secondary illam-btn--sm" onClick={handleLogout}>
            Sign Out
          </button>
        </div>
      </header>

      <main className="illam-main">
        {user.role === "customer" && tab !== "projects" && projects.length > 0 && (
          <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", marginBottom: "1rem", fontSize: "0.86rem" }}>
            <label htmlFor="illam-active-proj"><strong>Active Project:</strong></label>
            <select
              id="illam-active-proj"
              value={activeProjectId}
              onChange={(e) => setActiveProjectId(e.target.value)}
              style={{ padding: "0.35rem 0.6rem", borderRadius: 6, border: "1px solid #cbd5e1" }}
            >
              {projects.map((p) => (
                <option key={p.project_id} value={p.project_id}>
                  {p.name} — {p.location}
                </option>
              ))}
            </select>
          </div>
        )}

        {user.role === "customer" && tab === "projects" && <CustomerProjectApp />}
        {user.role === "customer" && tab === "planning" && <PlanningAndDesignView activeProject={activeProject} />}
        {tab === "resources" && <ResourceDiscoveryApp project={projectForDiscovery} />}
        {user.role === "customer" && tab === "progress" && <ProgressAndOrdersView activeProject={activeProject} />}
        {user.role === "customer" && tab === "ai" && <AiAssistantPanel activeProject={activeProject} />}

        {user.role === "engineer" && tab === "portal" && <EngineerDashboard user={user} />}
        {user.role === "labour" && tab === "portal" && <LabourDashboard user={user} />}
        {user.role === "supplier" && tab === "portal" && <SupplierDashboard user={user} />}
        {user.role === "admin" && tab === "portal" && <AdminDashboard />}
      </main>
    </div>
  );
}
