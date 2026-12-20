"""
ILLAM Backend - main.py

Central FastAPI entry point wiring:
  - SQLite persistence initialization + startup repository load
  - Secure CORS config
  - Auth & notifications (/api/v1/auth)
  - Resource discovery & bookings (/api/v1)
  - Projects, scheduling & stage assignments (/api/v1)
  - House planning evaluation (/api/v1/planning)
  - 3D designs, versioning & approval (/api/v1)
  - Material quotations & orders (/api/v1/orders)
  - Daily progress, budget/expenses & reviews (/api/v1)
  - Admin verification & audit logs (/api/v1/admin)
  - ILLAM AI Assistant (/api/ai)
"""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth.routers import router as auth_router
from app.db import init_db
from app.persistence import load_projects_into, load_resources_into
from app.platform.admin import router as admin_router
from app.platform.designs import router as designs_router
from app.platform.orders import router as orders_router
from app.platform.planning import router as planning_router
from app.platform.progress import router as progress_router
from app.projects.routers import _repo as _project_repo
from app.projects.routers import router as projects_router
from app.resources.routers import _repo as _resource_repo
from app.resources.routers import router as resources_router
from app.routers.ai import router as ai_router


def bootstrap_storage() -> None:
    init_db()
    load_resources_into(_resource_repo)
    load_projects_into(_project_repo)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    bootstrap_storage()
    yield


app = FastAPI(title="ILLAM API", version="1.0.0", lifespan=lifespan)

_allowed_origins = [
    o.strip()
    for o in os.environ.get("ILLAM_CORS_ORIGINS", "http://localhost:5173,http://localhost:3000").split(",")
    if o.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(resources_router)
app.include_router(projects_router)
app.include_router(planning_router)
app.include_router(designs_router)
app.include_router(orders_router)
app.include_router(progress_router)
app.include_router(admin_router)
app.include_router(ai_router)


@app.get("/health")
def health_check():
    return {"status": "ok", "version": "1.0.0"}
