"""
Day 20 - AI router tests.

IMPORTANT: when real FastAPI is NOT installed (as in the build sandbox),
this module installs a minimal stub of the `fastapi` names used by the
routers. The tests then call endpoint functions DIRECTLY, bypassing
FastAPI's HTTP layer, request-body validation and dependency injection.
They verify owner checks, guardrails, error mapping and response shape,
but they are NOT HTTP-level tests. The model is mocked; no real inference
runs here. When real FastAPI is present, the real module is used.
"""
import sys
import types
import unittest
from unittest import mock


def _install_fastapi_stub_if_missing():
    try:
        import fastapi  # noqa: F401
        return False
    except ImportError:
        pass

    m = types.ModuleType("fastapi")

    class HTTPException(Exception):
        def __init__(self, status_code, detail=None):
            super().__init__(detail)
            self.status_code = status_code
            self.detail = detail

    class APIRouter:
        def __init__(self, prefix="", **kwargs):
            self.prefix = prefix
            self.routes = {}

        def _register(self, method, path):
            def decorator(fn):
                self.routes[(method, self.prefix + path)] = fn
                return fn
            return decorator

        def get(self, path, **kwargs):
            return self._register("GET", path)

        def post(self, path, **kwargs):
            return self._register("POST", path)

        def put(self, path, **kwargs):
            return self._register("PUT", path)

        def patch(self, path, **kwargs):
            return self._register("PATCH", path)

        def delete(self, path, **kwargs):
            return self._register("DELETE", path)

    m.HTTPException = HTTPException
    m.APIRouter = APIRouter
    m.Depends = lambda dependency=None: dependency
    m.Query = lambda default=None, **kwargs: default
    m.status = types.SimpleNamespace(HTTP_201_CREATED=201, HTTP_204_NO_CONTENT=204)
    m.FastAPI = type("FastAPI", (), {"__init__": lambda self, **kw: None})
    sys.modules["fastapi"] = m
    return True


STUBBED = _install_fastapi_stub_if_missing()

from app.projects.models import Project  # noqa: E402
from app.projects.routers import CurrentUser, _repo as project_repo  # noqa: E402
from app.resources.routers import _repo as resource_repo  # noqa: E402
from app.services.illam_ai import AIServiceError  # noqa: E402

if STUBBED:
    from fastapi import HTTPException  # stub
else:  # pragma: no cover - only when real FastAPI is installed
    from fastapi import HTTPException

import app.routers.ai as ai_router  # noqa: E402
from app.routers.ai import ChatRequest, ChatResponse, chat, get_ai_context  # noqa: E402
from app.services.ai_guardrails import PROFESSIONAL_REVIEW_NOTE  # noqa: E402

OWNER = CurrentUser(user_id="owner-1", role="user")
OTHER = CurrentUser(user_id="other-2", role="user")


class AIRouterTests(unittest.TestCase):
    """Labelled: stubbed FastAPI (direct function calls) + mocked model."""

    @classmethod
    def setUpClass(cls):
        p = Project(owner_user_id="", name="Test House", location="Chennai",
                    budget=2000000.0, timeline_months=12)
        cls.project = project_repo.create_project(p, acting_user_id="owner-1")

    def _chat(self, question, user=OWNER, project_id=None):
        payload = ChatRequest(project_id=project_id or self.project.project_id, user_question=question)
        return chat(payload, user=user)

    # --- ownership -----------------------------------------------------
    def test_non_owner_cannot_chat_about_project(self):
        with mock.patch.object(ai_router, "ask_illam_with_formatted_prompt") as model:
            with self.assertRaises(HTTPException) as ctx:
                self._chat("Cement epadi check pannanum?", user=OTHER)
        self.assertEqual(ctx.exception.status_code, 403)
        model.assert_not_called()  # no model call for a non-owner

    def test_non_owner_cannot_read_context(self):
        with self.assertRaises(HTTPException) as ctx:
            get_ai_context(self.project.project_id, user=OTHER)
        self.assertEqual(ctx.exception.status_code, 403)

    def test_unknown_project_returns_404_for_chat_and_context(self):
        with self.assertRaises(HTTPException) as ctx:
            get_ai_context("does-not-exist", user=OWNER)
        self.assertEqual(ctx.exception.status_code, 404)
        with self.assertRaises(HTTPException) as ctx2:
            self._chat("hello", project_id="does-not-exist")
        self.assertEqual(ctx2.exception.status_code, 404)

    def test_owner_context_excludes_internal_fields(self):
        result = get_ai_context(self.project.project_id, user=OWNER)
        self.assertIsInstance(result, dict)
        self.assertNotIn("owner_user_id", str(result))
        self.assertNotIn("owner-1", str(result))

    # --- request validation (direct layer only) ------------------------
    def test_empty_question_rejected_422(self):
        with self.assertRaises(HTTPException) as ctx:
            self._chat("   ")
        self.assertEqual(ctx.exception.status_code, 422)

    def test_too_long_question_rejected_422(self):
        with self.assertRaises(HTTPException) as ctx:
            self._chat("a" * 2001)
        self.assertEqual(ctx.exception.status_code, 422)

    def test_chat_request_model_requires_fields(self):
        from pydantic import ValidationError
        with self.assertRaises(ValidationError):
            ChatRequest(project_id="x")  # user_question missing

    # --- happy path (MOCKED model) -------------------------------------
    def test_happy_path_uses_context_prompt_and_returns_shape(self):
        captured = {}

        def fake_model(prompt):
            captured["prompt"] = prompt
            return {"answer": "Cement bag quality-a check pannunga.", "model_version": "MOCK-V2"}

        with mock.patch.object(ai_router, "ask_illam_with_formatted_prompt", side_effect=fake_model):
            resp = self._chat("Cement quality epadi check panradhu?")

        self.assertIsInstance(resp, ChatResponse)
        self.assertEqual(set(ChatResponse.model_fields), {"answer", "model_version", "project_id"})
        self.assertEqual(resp.model_version, "MOCK-V2")
        self.assertEqual(resp.project_id, self.project.project_id)
        # Day 17 context and user question must reach the prompt
        self.assertIn("USER QUESTION", captured["prompt"])
        self.assertIn("Cement quality epadi check panradhu?", captured["prompt"])
        self.assertIn("PROJECT CONTEXT", captured["prompt"])

    # --- guardrails on output (MOCKED model) ----------------------------
    def test_banned_claim_is_removed_from_output(self):
        with mock.patch.object(ai_router, "ask_illam_with_formatted_prompt",
                               return_value={"answer": "This is 100% safe and legally approved.",
                                             "model_version": "MOCK-V2"}):
            resp = self._chat("Is my cement OK?")
        self.assertNotIn("100% safe", resp.answer)
        self.assertNotIn("legally approved", resp.answer.lower())
        self.assertIn("[removed unsupported claim]", resp.answer)

    def test_high_risk_question_gets_professional_review_note(self):
        with mock.patch.object(ai_router, "ask_illam_with_formatted_prompt",
                               return_value={"answer": "Check the beam size.", "model_version": "MOCK-V2"}):
            resp = self._chat("Can I rewire the load bearing wall?")
        self.assertIn(PROFESSIONAL_REVIEW_NOTE, resp.answer)

    def test_empty_model_output_gets_safe_fallback(self):
        with mock.patch.object(ai_router, "ask_illam_with_formatted_prompt",
                               return_value={"answer": "", "model_version": "MOCK-V2"}):
            resp = self._chat("Cement epadi check?")
        self.assertIn("couldn't produce a reliable answer", resp.answer)

    # --- safe model failure (MOCKED) ------------------------------------
    def test_model_failure_is_503_with_no_internal_paths(self):
        leaky = AIServiceError("V2 adapter not found at C:\\secret\\models\\v2")
        with mock.patch.object(ai_router, "ask_illam_with_formatted_prompt", side_effect=leaky):
            with self.assertRaises(HTTPException) as ctx:
                self._chat("Cement epadi check?")
        self.assertEqual(ctx.exception.status_code, 503)
        self.assertEqual(ctx.exception.detail, "AI service is currently unavailable.")
        self.assertNotIn("secret", str(ctx.exception.detail))


if __name__ == "__main__":
    unittest.main()
