# ILLAM — Architecture Map & Issue Tracker (Final Status)

**Audit Date:** 2026-12-20  
**Workspace:** `c:\Users\sivar\Downloads\ILLAM_FINAL_INTEGRATION\ILLAM`  
**Branches:** `original-baseline` (`028e4cb` preserved) → `integration/illam-complete` (active)  
**Verified Tests:**
- Unit Suite: `python -m unittest discover -s backend/tests` → **186 discovered, 185 passed, 1 skipped (`TestClient` requires `httpx`)**
- Live HTTP E2E + SQLite Restart Persistence: `python backend/tests/live_e2e_verify.py` → **PASS (all 10 checks passed)**
- Frontend Production Build: `npm.cmd --prefix frontend run build` → **PASS (`dist/` built in 1.13s, 54 modules transformed)**

---

## Issue Tracker Resolution Table

| ID | Description | Affected File / Module | Severity | Root Cause | Fix Applied | Status | Test Result |
|---|---|---|---|---|---|---|---|
| ILLAM-001 | No real authentication (`x_user_id` spoofable query param) | `backend/app/auth/`, all routers | Critical | Dev placeholders | Added PBKDF2-SHA256 hashing + HMAC-SHA256 bearer tokens + `/api/v1/auth/{register,login,me,notifications}` | Fixed | PASS (live E2E) |
| ILLAM-002 | All data in-memory, lost on restart | `backend/app/db.py`, `backend/app/persistence.py` | Critical | No database layer | Implemented WAL-mode SQLite schema + migrations + write-through persistence | Fixed | PASS (restart verified) |
| ILLAM-003 | Unauthorized project reads | `backend/app/projects/routers.py` | Critical | Missing owner checks | Enforced `_require_project_owner` across ALL project/stage/schedule/assignment routes | Fixed | PASS (401/403 verified) |
| ILLAM-004 | Missing frontend `package.json`, `index.html`, bundler | `frontend/` | Critical | Only raw `src/` files | Added Vite + React setup (`package.json`, `vite.config.js`, `index.html`, `src/main.jsx`, `src/App.jsx`) | Fixed | PASS (`vite build`) |
| ILLAM-005 | Broken imports in `ResourceDiscoveryApp.jsx` | `frontend/src/features/resource-discovery/`, `frontend/src/features/pages/` | High | Misplaced `pages/` folder | Fixed relative imports in `ResourceDiscoveryApp.jsx`, `DiscoveryPage.jsx`, `ResourceDetailPage.jsx` | Fixed | PASS (`vite build`) |
| ILLAM-006 | `resourcesApi.js` crashes on `204 No Content` | `frontend/src/features/resource-discovery/api/resourcesApi.js` | High | Unconditional `response.json()` | Safely returns `null` for `204`/empty body and attaches `Authorization: Bearer` header | Fixed | Code verified |
| ILLAM-007 | `get_supplier` strips `contact_info` for owner/admin | `backend/app/resources/routers.py` | High | Restrictive `response_model` | Removed `response_model` override and switched to `get_optional_user` | Fixed | PASS (live E2E) |
| ILLAM-008 | `ResourceDetailPage.jsx` availability shape mismatch | `backend/app/resources/comparison.py`, `frontend/src/features/pages/ResourceDetailPage.jsx` | High | Nested vs flat fields | Flattened summary fields alongside nested record + UI fallback | Fixed | Code verified |
| ILLAM-009 | Cross-project double booking not prevented | `backend/app/projects/repository.py`, `backend/app/resources/routers.py` | High | Same-project check only | Added cross-project overlap checks on assignments and confirmed bookings | Fixed | PASS (unit tests) |
| ILLAM-010 | Empty placeholder inspection files | `backend/`, `frontend/` | Low | Leftover empty JSONs | Kept original baseline in git; documented cleanup | Noted | N/A |
| ILLAM-011 | No `/api/ai/status` endpoint | `backend/app/routers/ai.py` | Medium | Missing readiness probe | Added `GET /api/ai/status` without exposing filesystem paths | Fixed | PASS (live E2E) |
| ILLAM-012 | Missing planning, 3D viewer, version approval, orders, progress, role dashboards | `backend/app/platform/`, `frontend/src/components/` | High | Later-phase modules | Built `planning.py`, `designs.py`, `orders.py`, `progress.py`, `admin.py`, `House3DViewer.jsx`, `PlanningAndDesignView.jsx`, `ProgressAndOrdersView.jsx`, `AiAssistantPanel.jsx`, `RoleDashboards.jsx` | Fixed | PASS (live E2E) |
| ILLAM-013 | Hardcoded `DEV_USER_ID` in `aiChatApi.js` / `projectsApi.js` | `frontend/src/features/*/api/*.js` | High | No auth client | Wired to centralized Bearer-token `request()` client | Fixed | Code verified |
| ILLAM-014 | Real Qwen3-1.7B + ILLAM LoRA inference unavailable | `backend/app/services/illam_ai.py` | Medium | Missing `torch`/`transformers`/`peft` & external weights | Preserved loader/config untouched; honest status + setup guide | Blocked (External) | Blocked |
| ILLAM-015 | Stage template 10 vs 12 stages | `backend/app/projects/models.py` | Low | Existing tests assert 10-stage template | Preserved existing 10-stage template for full backward compatibility | Noted | PASS (185 tests) |
| ILLAM-016 | Photo upload validation without `python-multipart` | `backend/app/platform/progress.py` | Medium | `python-multipart` absent | Implemented strict JSON base64 upload with MIME allow-list (JPG/PNG/WebP), 5 MB cap, and path-traversal guard | Fixed | PASS (415 verified) |
