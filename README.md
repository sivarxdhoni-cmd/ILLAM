# ILLAM — Integrated Construction Planning & Management Platform

ILLAM is a full-stack construction management platform connecting homeowners, engineers, labour/contractor teams, material suppliers, and admins — with interactive 3D house planning, version-locked design approval, scheduling, daily site tracking, budget monitoring, and optional **Qwen3-1.7B + ILLAM LoRA** AI assistance.

> Original Day 1–20 baseline is preserved untouched on git branch `original-baseline` (`028e4cb`). Active integrated code lives on `integration/illam-complete`.

---

## Key Capabilities

- **Authentication & RBAC (`backend/app/auth/`)**: PBKDF2-SHA256 password hashing (260,000 iterations), HMAC-SHA256 bearer tokens, self-registration for `customer`, `engineer`, `labour`, and `supplier`, admin-only verification, audit logs, and notifications.
- **Persistent SQLite Database (`backend/app/db.py` & `persistence.py`)**: WAL-mode SQLite with schema migrations, foreign keys, and indexes persisting across server restarts (`ILLAM_DB_PATH`, default `backend/data/illam.db`).
- **House Planning & Cost Estimator (`/api/v1/planning/evaluate`)**: Converts cents/sq.ft, calculates indicative setbacks & buildable area, and returns 3 clearly-labeled **conceptual** design alternatives (Economy / Standard / Premium).
- **3D House Visualization & Immutable Design Approval (`House3DViewer.jsx` & `/api/v1/designs`)**: Rotatable/zoomable interactive 3D house exterior + floor-plan viewer synchronized with dimensions and colors. Once approved, a version is locked as immutable; subsequent changes create a new `Draft` revision requiring fresh approval.
- **Resource Discovery & Booking (`/api/v1/{suppliers,engineers,labour-teams,requests}`)**: Public browsing hides private `contact_info`; owners/admins see full records. Cross-project overlap checks prevent double booking.
- **Material Quotations & Orders (`/api/v1/orders`)**: Request quotes, submit supplier pricing + transport cost, track dispatch/delivery/confirmation, and show transparent referral fees.
- **Daily Progress Tracking & Budget (`/api/v1/projects/{id}/{progress,budget}`)**: Site updates, labour count, daily expenses auto-recorded into budget, validated photo uploads (JPEG/PNG/WebP, max 5 MB), and design-deviation alerts.
- **AI Assistant (`/api/ai/{status,context,chat}`)**: Existing `illam_ai.py` Qwen3-1.7B + V2/V1 LoRA loader preserved untouched. `GET /api/ai/status` reports readiness without exposing filesystem paths.

---

## Quick Start

### 1. Environment Configuration
Copy `.env.example` to `.env` and fill in `ILLAM_SECRET_KEY` and optional model paths.

### 2. Backend (FastAPI + SQLite)
```powershell
cd backend
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```
- API Docs: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/health`

### 3. Frontend (React + Vite)
```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```
- App URL: `http://localhost:5173` (proxies `/api` and `/health` to `http://127.0.0.1:8000`).

### 4. Production Frontend Build
```powershell
cd frontend
npm.cmd run build
```

---

## Running Tests

### Unit Tests (185 stdlib tests)
```powershell
$env:PYTHONPATH="backend"
.\backend\venv\Scripts\python.exe -m unittest discover -s backend\tests -v
```

### Live HTTP End-to-End & Restart Persistence Verification
```powershell
.\backend\venv\Scripts\python.exe backend\tests\live_e2e_verify.py
```

---

## Optional: Connecting the Existing Qwen3-1.7B + ILLAM LoRA Model
The existing model loader in `backend/app/services/illam_ai.py` is preserved unchanged. To enable live inference on a machine with your weights:
1. Install optional AI packages: `pip install -r backend/requirements-ai.txt`
2. Set `ILLAM_BASE_MODEL_PATH`, `ILLAM_V2_ADAPTER_PATH`, and `ILLAM_V1_ADAPTER_PATH` in `.env`
3. Restart the backend and check `GET http://127.0.0.1:8000/api/ai/status`

---

## Known Limitations / Blockers
- **Live Qwen3-1.7B + LoRA inference** is blocked in this environment because `torch`/`transformers`/`peft` are not installed and the trained adapter weights live outside this workspace.
- **Conceptual drawings & estimates**: House plans, setbacks, cost estimates, and 3D views are conceptual planning aids — not legally approved architectural/structural drawings.
- **Photo-based deviation check**: Supports engineer-verified measurements and manual deviation alerts; automated photogrammetry/CV measurement is not included.
