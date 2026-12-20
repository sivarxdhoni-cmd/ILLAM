"""
ILLAM Backend - main.py

Entry point wiring the resource-discovery router (Day 9) into a FastAPI
app. *** NOT EXECUTED IN THIS SANDBOX *** - see backend/README.md for
how to install and run this for real.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.resources.routers import router as resources_router
from app.routers.ai import router as ai_router
from app.projects.routers import router as projects_router

app = FastAPI(title="ILLAM API", version="0.1.0")

# Day 13: the React dev server and the API run on different origins/ports
# in local dev - without this, every browser request from the frontend
# would be blocked by CORS before it ever reaches these routers. Origins
# are read from an env var so production can lock this down to the real
# deployed frontend URL instead of the permissive local-dev default.
import os

_allowed_origins = os.environ.get("ILLAM_CORS_ORIGINS", "http://localhost:5173,http://localhost:3000").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(resources_router)
app.include_router(ai_router)
app.include_router(projects_router)


@app.get("/health")
def health_check():
    return {"status": "ok"}
