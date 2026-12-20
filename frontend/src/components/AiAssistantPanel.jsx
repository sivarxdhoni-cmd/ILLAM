import React, { useEffect, useState } from "react";
import { askIllam, getAiStatus } from "../features/ai/api/aiChatApi";

export function AiAssistantPanel({ activeProject }) {
  const [status, setStatus] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    getAiStatus().then(setStatus).catch(() => setStatus({ ready: false, message: "Could not reach AI status endpoint." }));
  }, []);

  async function handleSend(e) {
    e.preventDefault();
    if (!input.trim() || !activeProject?.project_id) return;
    const question = input.trim();
    setInput("");
    setMessages((prev) => [...prev, { role: "user", text: question }]);
    setBusy(true);
    try {
      const res = await askIllam(activeProject.project_id, question);
      setMessages((prev) => [...prev, { role: "ai", text: res.answer, version: res.model_version }]);
    } catch (err) {
      setMessages((prev) => [...prev, { role: "ai", text: `Unable to get AI response: ${err.message}`, error: true }]);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="illam-panel">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.5rem" }}>
        <h2 style={{ margin: 0 }}>ILLAM AI Assistant (Qwen3-1.7B + LoRA)</h2>
        {status && (
          <span className={`illam-badge-pill ${status.ready ? "illam-badge-pill--ok" : "illam-badge-pill--warn"}`}>
            {status.ready ? "Model Ready" : "Weights/Deps Not Loaded"}
          </span>
        )}
      </div>
      {status && !status.ready && (
        <div className="illam-disclaimer">
          <strong>Configuration Notice:</strong> {status.message} Connect your local Qwen3-1.7B + ILLAM LoRA adapter paths in <code>.env</code> and install <code>backend/requirements-ai.txt</code> to enable live model inference. No external AI API is substituted.
        </div>
      )}
      {!activeProject ? (
        <p style={{ color: "#475569" }}>Select a project in <strong>My Projects</strong> to chat with project-specific context.</p>
      ) : (
        <>
          <p style={{ fontSize: "0.84rem", color: "#475569" }}>Active context: <strong>{activeProject.name}</strong> ({activeProject.location})</p>
          <div className="illam-chat-log">
            {messages.length === 0 && (
              <p style={{ color: "#64748b", fontSize: "0.86rem", margin: 0 }}>
                Ask about your schedule, required materials, stage dependencies, or planning guidance.
              </p>
            )}
            {messages.map((m, i) => (
              <div key={i} className={`illam-msg ${m.role === "user" ? "illam-msg--user" : "illam-msg--ai"}`}>
                {m.text}
                {m.version && <div style={{ fontSize: "0.72rem", color: "#64748b", marginTop: "0.25rem" }}>Model: {m.version}</div>}
              </div>
            ))}
          </div>
          <form onSubmit={handleSend} style={{ display: "flex", gap: "0.5rem" }}>
            <input
              style={{ flex: 1, padding: "0.55rem", borderRadius: 6, border: "1px solid #cbd5e1" }}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask ILLAM about your project (Tamil, English, or Tanglish)…"
            />
            <button type="submit" className="illam-btn illam-btn--primary" disabled={busy || !input.trim()}>
              {busy ? "Thinking…" : "Send"}
            </button>
          </form>
        </>
      )}
    </div>
  );
}
