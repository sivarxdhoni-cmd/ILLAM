# ILLAM — Local Setup

ILLAM is a Tamil Nadu construction planning and resource discovery platform
(FastAPI backend, React frontend, optional Qwen3-1.7B + LoRA assistant).

**Status and limits (read first)**
- Development identity is a placeholder: user id is passed as the `x_user_id`
  query parameter. It is **not authentication** and must be replaced before any
  real deployment.
- All data is in memory. Restarting the backend clears projects, resources and assignments.
- The AI assistant needs `torch`, `transformers` and `peft` plus the model
  and adapter files. Without them, `/api/ai/chat` returns 503 with a generic message.
  Real model inference has not been verified in the build environment.
- No database, no Docker, no paid or external deployment is included.

## Prerequisites
- Python 3.10+ (backend)
- Node.js 18+ and npm (frontend)
- Optional for AI only: torch, transformers, peft, and the model/adapter files

## Configuration
Copy `.env.example` to `.env` and fill in local paths. Do not commit `.env`.
Model weights and adapters are never part of this repository.

## Backend
Tested with Python 3.13. The unit suite needs only the standard library.
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m unittest discover -s tests          # 185 tests (stdlib; no server needed; FastAPI stub used if fastapi is absent)
uvicorn app.main:app --reload --port 8000
```
Health check: `GET http://localhost:8000/health`

Optional AI dependencies (real inference only): `pip install -r requirements-ai.txt`
The AI endpoints need FastAPI installed; the test suite uses a stub when it is missing.

## Frontend (source only — NOT RUNNABLE FROM THIS ZIP)
`frontend/src/` contains the React feature code, but this package does **not**
include a `package.json`, bundler config or dev server. The earlier days built
it with esbuild and tested it in a headless browser with mocked fetch; that
tooling was not carried into this package, so no frontend run command is
provided here. To run it, create a bundler project around `frontend/src`,
then proxy `/api` to `http://localhost:8000`.

## Key endpoints
- Resources: `/api/v1/suppliers`, `/api/v1/engineers`, `/api/v1/labour-teams`,
  `/api/v1/materials/{category}/compare`, `/api/v1/requests`
- Projects: `/api/v1/projects`, `/api/v1/stages/{id}/...`, `/api/v1/assignments/{id}`
- AI: `POST /api/ai/chat` body `{project_id, user_question}`; `GET /api/ai/context/{project_id}`
- Health: `GET /health`
- Identity for all of the above: `x_user_id` query parameter (see Security below).

## Security — production blockers
- **Identity is not authentication.** `x_user_id` is a plain query parameter that any client
  can change. Owner checks on projects and AI endpoints stop accidental cross-user access
  only. They do not stop a spoofed identity. Do not deploy this to real users.
- No login, token, session, or role verification exists.
- No rate limiting, audit logging, or HTTPS termination configuration.
- Data is in memory (no persistence, no backup).
- The AI model is not verified end to end (see Model fallback).

## Model fallback
The service tries the V2 adapter first, then V1. If both are missing it returns a
safe error and never exposes filesystem paths to the client.
