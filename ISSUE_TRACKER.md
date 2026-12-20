# ILLAM — Architecture Map & Issue Tracker

**Audit Date:** 2026-12-20  
**Workspace:** `c:\Users\sivar\Downloads\ILLAM_FINAL_INTEGRATION\ILLAM`  
**Baseline Test Run:** `python -m unittest discover -s backend/tests -v` → **185 tests passed (0.059s)**  
**Environment:** Windows, Python 3.11 (`backend/venv` with FastAPI 0.168.3, Pydantic 2.14.4, Uvicorn 0.58.0, python-dotenv 1.2.4), Node.js v24.19.0. No `torch`/`transformers`/`peft` installed; no local model weights found inside this workspace.

---

## 1. Existing Architecture Map

```text
ILLAM/
├── .env.example                          # Env config template (CORS, Qwen3-1.7B + LoRA V1/V2 paths)
├── README.md                             # Existing local setup & honesty notes
├── backend/
│   ├── README.md                         # Day 9 backend notes
│   ├── requirements.txt                  # fastapi, uvicorn, pydantic
│   ├── requirements-ai.txt               # optional: torch, transformers, peft (unpinned)
│   ├── backend-openapi-inspection.json   # EMPTY (0 bytes)
│   ├── app/
│   │   ├── main.py                       # FastAPI app, CORS, mounts 3 routers, GET /health
│   │   ├── resources/                    # Suppliers, Engineers, Labour Teams, Material Comparison, Requests
│   │   │   ├── models.py                 # Pure dataclasses + enums (Location, AvailabilityRecord, MaterialListing, Supplier, Engineer, LabourTeam, ResourceRequest)
│   │   │   ├── repository.py             # In-memory ResourceRepository (ownership + admin verification + request transitions)
│   │   │   ├── search.py                 # Pure-Python filtering, sorting, Haversine distance, pagination
│   │   │   ├── comparison.py             # Material comparison table + public serialization (strips contact_info/owner_user_id)
│   │   │   ├── schemas.py                # Pydantic request/response models
│   │   │   └── routers.py                # /api/v1/{suppliers,engineers,labour-teams,materials,requests}
│   │   ├── projects/                     # Customer Projects, Stages, Scheduling, Assignments
│   │   │   ├── models.py                 # Dataclasses + DEFAULT_STAGE_TEMPLATE (10 stages)
│   │   │   ├── repository.py             # In-memory ProjectRepository (chained stage deps, overlap conflict check)
│   │   │   ├── scheduling.py             # Pure-Python date-range, dependency, delay, timeline, progress logic
│   │   │   ├── schemas.py                # Pydantic schemas
│   │   │   └── routers.py                # /api/v1/{projects,stages,assignments}
│   │   ├── routers/
│   │   │   └── ai.py                     # POST /api/ai/chat, GET /api/ai/context/{project_id}
│   │   └── services/
│   │       ├── illam_ai.py               # Lazy singleton Qwen3-1.7B + LoRA loader (V2 -> V1 fallback)
│   │       ├── ai_context.py             # Deterministic project/schedule/resource context & prompt formatter
│   │       └── ai_guardrails.py          # Input validation, injection markers, banned-claim filter, high-risk note
│   └── tests/                            # 9 unittest modules (185 tests, stdlib/stubbed FastAPI)
└── frontend/
    ├── backend-openapi-inspection.json   # EMPTY (0 bytes)
    ├── package-lock.json                 # EMPTY stub (87 bytes); NO package.json or bundler config
    ├── smoketest-entry.js                # Old esbuild entry for CustomerProjectApp
    └── src/features/
        ├── ai/api/aiChatApi.js           # Client for /api/ai/chat & /api/ai/context/{id}
        ├── customer-project/             # MyProjectsPage, ProjectDashboardPage, SchedulePage, Wizard, Timeline, Stages
        ├── pages/                        # MISPLACED: DiscoveryPage.jsx, ResourceDetailPage.jsx, desktop.ini
        └── resource-discovery/           # ResourceDiscoveryApp, API clients, Badges, Filters, Cards, Comparison, RequestForm
```

---

## 2. Feature Classification Matrix

| Feature Area | Status | Notes |
|---|---|---|
| Backend Resource Discovery (Suppliers, Engineers, Labour Teams) | Implemented and verified | Pure-Python domain/search/comparison tested via unit tests; FastAPI routes need auth & bug fixes |
| Material Comparison API | Implemented and verified | `/api/v1/materials/{category}/compare` works; lacks transport cost/delivery time/stock qty |
| Customer Project Creation & Stage Template | Implemented and verified | 10-stage chained template, dimensions, budget, timeline |
| Construction Scheduling & Delay Detection | Implemented and verified | Pure-Python date/dependency/delay/timeline rules tested |
| Stage Assignments & Same-Project Overlap Check | Partially implemented | Prevents overlap within same project; does **not** check cross-project bookings or calculate real availability |
| AI Context Builder & Guardrails | Implemented and verified | Deterministic context, prompt separation, banned claims & high-risk review note |
| AI Model Loading & Real Inference (Qwen3-1.7B + LoRA) | Blocked by missing dependencies or information | `torch`/`transformers`/`peft` not installed and adapter weights live outside workspace (`C:\Users\sivar\OneDrive\Desktop\illam\outputs\illam-qwen3`) |
| Persistent Database (SQLite/Postgres + migrations) | Missing | Currently 100% in-memory; restart wipes all data |
| Authentication & Role-Based Access Control (JWT/Password Hash) | Missing | Currently uses spoofable `x_user_id` & `x_user_role` query parameters |
| Frontend Build & Dev Server (`package.json`, Vite, `index.html`) | Missing | Source files only; cannot run or build frontend |
| Frontend `DiscoveryPage` / `ResourceDetailPage` Integration | Partially implemented | Misplaced under `frontend/src/features/pages/`; broken relative imports |
| House Planning & Cost Estimation Engine | Missing | Only stores raw project inputs; no evaluation of setbacks, built-up area, or cost alternatives |
| 3D House Visualization & Design Versioning/Approval | Missing | Disclaimer text only; no Three.js/3D viewer, floor plan, or immutable version approval |
| Dedicated Engineer / Labour / Supplier / Admin Dashboards | Missing | No role-based login or separate portal dashboards |
| Material Orders, Quotations, Delivery Tracking | Partially implemented | Basic `ResourceRequest` exists; no quotation, order lifecycle, or quantity confirmation |
| Daily Construction Progress Tracking (photos, attendance, expenses) | Missing | Only stage status & planned/actual dates exist |
| Approved 3D Design vs Actual Construction Tracking | Missing | Not implemented |
| Automated End-to-End Tests (real FastAPI + real DB + frontend build) | Missing | Existing 185 tests use stdlib / FastAPI stubs |

---

## 3. Issue Tracker

| ID | Description | Affected File / Module | Severity | Root Cause | Proposed Fix | Status | Test Result |
|---|---|---|---|---|---|---|---|
| ILLAM-001 | No real authentication; `x_user_id` and `x_user_role` are spoofable query params | `backend/app/resources/routers.py`, `backend/app/projects/routers.py`, `backend/app/routers/ai.py` | Critical | Dev placeholder stubs duplicated in two routers | Build `backend/app/auth/` with PBKDF2-SHA256 password hashing (stdlib), HMAC-signed JWT-like bearer tokens (no extra deps), `User` table, `/api/v1/auth/{register,login,me}`, and role-based `get_current_user` dependency | Pending | Not tested |
| ILLAM-002 | All data is in-memory and lost on server restart | `backend/app/resources/repository.py`, `backend/app/projects/repository.py` | Critical | No database layer implemented | Build persistent SQLite database layer (`backend/app/db.py` using Python stdlib `sqlite3` with versioned schema migrations, indexes, and foreign keys) storing users, projects, stages, assignments, designs, bookings, progress, expenses, resources, orders, notifications, audit logs | Pending | Not tested |
| ILLAM-003 | Unauthorized project reads: `GET /projects?owner=...`, `GET /projects/{id}`, stages, schedule, assignments have no ownership check | `backend/app/projects/routers.py` | Critical | Missing `Depends(get_current_user)` and owner/assigned-role verification | Require authenticated user and verify owner, assigned professional, or admin on all project read/write endpoints | Pending | Not tested |
| ILLAM-004 | Frontend has no `package.json`, `index.html`, or bundler config (cannot build or run) | `frontend/` | Critical | Only raw `src/` files and empty 87-byte `package-lock.json` were packaged | Add Vite + React + Three.js setup (`package.json`, `vite.config.js`, `index.html`, `src/main.jsx`, `src/App.jsx`) proxying `/api` to `http://127.0.0.1:8000` | Pending | Not tested |
| ILLAM-005 | Broken imports in `ResourceDiscoveryApp.jsx` (`./pages/DiscoveryPage` not found) | `frontend/src/features/resource-discovery/ResourceDiscoveryApp.jsx`, `frontend/src/features/pages/` | High | `DiscoveryPage.jsx` and `ResourceDetailPage.jsx` sit in `features/pages/` instead of `features/resource-discovery/pages/` | Move or update imports to `../pages/DiscoveryPage` and `../pages/ResourceDetailPage` (cleanest: move into `resource-discovery/pages/` and keep re-export if needed; remove stray `desktop.ini`) | Pending | Not tested |
| ILLAM-006 | `resourcesApi.js` `request()` crashes on `204 No Content` (`DELETE /assignments/{id}`) | `frontend/src/features/resource-discovery/api/resourcesApi.js` | High | Unconditional `response.json()` on empty body | Return `null` when `response.status === 204` or body is empty; also attach `Authorization: Bearer <token>` from auth storage | Pending | Not tested |
| ILLAM-007 | `get_supplier` strips `contact_info` even for owner/admin; requires auth just to view public profile | `backend/app/resources/routers.py` | High | `response_model=SupplierResponse` overrides `to_public_dict(include_private=True)`; `Optional[CurrentUser] = Depends(get_current_user)` still enforces required query param | Remove restrictive `response_model` or return explicit dict; add `get_optional_user` so public browsing works without login while owner/admin get private fields | Pending | Not tested |
| ILLAM-008 | `ResourceDetailPage.jsx` expects flat `availability_status` / `current_project_ref` / `next_available_date`, but backend returns nested `availability.{status,...}` | `frontend/src/features/pages/ResourceDetailPage.jsx`, `backend/app/resources/comparison.py` | High | Schema/serializer mismatch between `schemas.py` and `to_public_dict()` | Support nested `availability` in `to_public_dict()` AND normalize/flatten in UI helper so both shapes render cleanly | Pending | Not tested |
| ILLAM-009 | Cross-project double booking is not prevented; availability is manual instead of computed from bookings/assignments | `backend/app/projects/repository.py`, `backend/app/resources/repository.py` | High | Overlap check filters `a.project_id == project.project_id` and ignores `ResourceRequest`/bookings across projects | Check overlapping dates across **all** projects' active assignments and confirmed bookings; compute effective availability dynamically | Pending | Not tested |
| ILLAM-010 | Empty placeholder files (`backend-openapi-inspection.json` in both `backend/` and `frontend/`) and stray `desktop.ini` | `backend/`, `frontend/`, `frontend/src/features/pages/` | Low | Artifacts left from earlier inspection | Clean up or regenerate after API is verified | Pending | Not tested |
| ILLAM-011 | `ask_illam_with_prompt` and `ask_illam_with_formatted_prompt` duplicate generation logic; no safe fallback endpoint/status when model weights missing | `backend/app/services/illam_ai.py`, `backend/app/routers/ai.py` | Medium | Iterative Day 18 development left both functions; no `/api/ai/status` health endpoint | Add `GET /api/ai/status` reporting availability without exposing filesystem paths; provide deterministic, clearly-labeled planning-guidance fallback mode when weights/deps are unavailable (never pretending to be real model output) | Pending | Not tested |
| ILLAM-012 | Missing House Planning evaluation, 3D visualization, design versioning/approval, daily progress, budget tracking, supplier orders, and role-based dashboards | `backend/app/`, `frontend/src/` | High | Features planned for later integration | Add modular routers/tables/UI pages for: Planning & Cost Alternatives, 3D Interactive Viewer (Three.js parametric model synced with dimensions & room layout) + immutable version approval, Daily Progress & Budget/Expenses, Material Orders/Quotations, Notifications, Audit Logs, and Role Dashboards (Customer, Engineer, Labour/Contractor, Supplier, Admin) | Pending | Not tested |
| ILLAM-013 | `aiChatApi.js` and `projectsApi.js` hardcode `DEV_USER_ID = "customer-demo-user"` | `frontend/src/features/ai/api/aiChatApi.js`, `frontend/src/features/customer-project/api/projectsApi.js` | High | No login/session context existed | Replace with authenticated `Authorization: Bearer <token>` header from centralized auth client | Pending | Not tested |
| ILLAM-014 | Real Qwen3-1.7B + ILLAM LoRA model inference cannot execute in this environment | `backend/app/services/illam_ai.py` | Medium (External Blocker) | Missing `torch`/`transformers`/`peft` packages and adapter weights stored outside workspace | Keep existing loader/config intact and untouched; document exact `.env` setup & verification command once weights/GPU are connected | Blocked | Blocked |
| ILLAM-015 | Stage template has 10 stages vs 12 requested stages (roofing/slab & structural split) | `backend/app/projects/models.py` | Low | Earlier Day 14 template combined Brickwork/Roofing and Electrical/Plumbing | Keep backward compatibility with existing tests while allowing 12-stage option for new full construction projects | Pending | Not tested |
| ILLAM-016 | No CORS credentials/origin hardening or security headers / upload validation | `backend/app/main.py` | Medium | Basic local-dev CORS setup | Strip whitespace from `ILLAM_CORS_ORIGINS`, validate file upload MIME/size/path safely for progress photos | Pending | Not tested |
