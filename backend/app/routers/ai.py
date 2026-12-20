"""
ILLAM Backend - AI Chat Router
backend/app/routers/ai.py

POST /api/ai/chat        - user question -> Day 17 context -> Day 17 prompt
                           formatter -> V2 model (V1 fallback) -> Day 19 guardrails.
GET  /api/ai/context/{id} - normalized display-safe context for a project.

Thin HTTP layer only. Both endpoints require the same placeholder identity
as the project API (x_user_id query param) and are restricted to the project
owner. The identity scheme is NOT production auth.
"""

from fastapi import APIRouter, Depends, HTTPException

from pydantic import BaseModel

from app.projects.repository import NotFoundError as ProjectNotFoundError
from app.projects.routers import CurrentUser, get_current_user, _repo as _project_repo
from app.resources.routers import _repo as _resource_repo
from app.services.ai_context import ContextBuildError, build_ai_context, format_prompt_context
from app.services.ai_guardrails import GuardrailError, apply_output_guardrails, validate_question
from app.services.illam_ai import AIServiceError, ask_illam_with_formatted_prompt

router = APIRouter(prefix="/api/ai")


class ChatRequest(BaseModel):
    project_id: str
    user_question: str


class ChatResponse(BaseModel):
    answer: str
    model_version: str
    project_id: str


def _require_project_owner(project_id: str, user: CurrentUser) -> None:
    """Owner-only access. Returns 404 for unknown projects and 403 for
    projects owned by someone else (no data is built for non-owners)."""
    try:
        project = _project_repo.get_project(project_id)
    except ProjectNotFoundError:
        raise HTTPException(status_code=404, detail="Project not found.")
    if project.owner_user_id != user.user_id:
        raise HTTPException(status_code=403, detail="You do not have access to this project.")


@router.post("/chat", response_model=ChatResponse)
def chat(payload: ChatRequest, user: CurrentUser = Depends(get_current_user)):
    """Day 18: user question -> project_id -> Day 17 context -> Day 17
    prompt formatter -> V2 model (V1 fallback) -> response. Never
    bypasses the context layer. Internal model paths are never
    included in error messages returned to the client."""
    _require_project_owner(payload.project_id, user)

    try:
        question = validate_question(payload.user_question)
    except GuardrailError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    try:
        context = build_ai_context(payload.project_id, _project_repo, _resource_repo)
    except ContextBuildError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    prompt = format_prompt_context(context, question)

    try:
        result = ask_illam_with_formatted_prompt(prompt)
    except AIServiceError:
        # Generic message - the underlying error can contain internal
        # filesystem paths (Day 18 Task 7: do not expose model paths).
        raise HTTPException(status_code=503, detail="AI service is currently unavailable.")

    guarded = apply_output_guardrails(result.get("answer"), question)
    return ChatResponse(answer=guarded["answer"], model_version=result["model_version"], project_id=payload.project_id)


@router.get("/status")
def get_ai_status():
    """Reports whether real AI dependencies and LoRA adapter directories
    are available without exposing any internal filesystem paths."""
    import os
    from app.services import illam_ai

    deps_available = False
    try:
        import torch  # noqa: F401
        import transformers  # noqa: F401
        import peft  # noqa: F401
        deps_available = True
    except ImportError:
        deps_available = False

    v2_present = os.path.isdir(illam_ai.V2_ADAPTER_PATH)
    v1_present = os.path.isdir(illam_ai.V1_ADAPTER_PATH)
    return {
        "ready": deps_available and (v2_present or v1_present),
        "dependencies_installed": deps_available,
        "v2_adapter_available": v2_present,
        "v1_adapter_available": v1_present,
        "message": (
            "ILLAM Qwen3-1.7B + LoRA model is configured and ready."
            if deps_available and (v2_present or v1_present)
            else "AI model dependencies or adapter weights are not configured on this server."
        ),
    }


@router.get("/context/{project_id}")
def get_ai_context(project_id: str, user: CurrentUser = Depends(get_current_user)):
    """Day 17 Task 3: returns the normalized AI context for a project.
    Internal-only fields (owner_user_id, raw stage/assignment IDs) are
    excluded - build_ai_context() only ever includes display-safe data."""
    _require_project_owner(project_id, user)
    try:
        return build_ai_context(project_id, _project_repo, _resource_repo)
    except ContextBuildError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
