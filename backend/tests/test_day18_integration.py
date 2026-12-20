"""tests/test_day18_integration.py - Day 18. MOCKED inference only:
real Qwen3-1.7B + V2 adapter inference was NOT executed here (no torch/
transformers/peft/GPU/model files in this environment)."""

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.projects.models import Dimensions, Project, ProjectType
from app.projects.repository import ProjectRepository
from app.resources.repository import ResourceRepository
from app.services import illam_ai
from app.services.ai_context import ContextBuildError, build_ai_context, format_prompt_context
from app.services.illam_ai import AIServiceError, _LoadedModel, ask_illam_with_formatted_prompt, reset_model_cache


def fake_loader_factory(answer="Foundation starts after site preparation.", version="V2"):
    tok = MagicMock()
    tok.apply_chat_template.return_value = "PROMPT"
    tok.return_value = {"input_ids": [[1, 2, 3]]}
    tok.decode.return_value = answer
    model = MagicMock()
    model.generate.return_value = [[1, 2, 3, 4]]
    return (lambda: _LoadedModel(model=model, tokenizer=tok, model_version=version)), model, tok


def make_project():
    return Project(name="Kumar House", project_type=ProjectType.NEW_CONSTRUCTION, location="Chennai",
                    dimensions=Dimensions(plot_length_ft=40, plot_width_ft=30, floors=2),
                    bedrooms=3, budget=2500000, timeline_months=12)


class TestDay18(unittest.TestCase):
    def setUp(self):
        reset_model_cache()
        self.prepo, self.rrepo = ProjectRepository(), ResourceRepository()
        self.project = self.prepo.create_project(make_project(), acting_user_id="c1")

    def test_configuration_defaults_and_v2_primary(self):
        self.assertTrue(illam_ai.V2_ADAPTER_PATH.endswith("final_adapter"))
        self.assertGreater(illam_ai.MAX_NEW_TOKENS, 0)
        self.assertIsInstance(illam_ai.TEMPERATURE, float)
        self.assertIsInstance(illam_ai.TOP_P, float)
        self.assertNotEqual(illam_ai.V2_ADAPTER_PATH, illam_ai.V1_ADAPTER_PATH)

    def test_empty_prompt_rejected(self):
        loader, _, _ = fake_loader_factory()
        with self.assertRaises(AIServiceError):
            ask_illam_with_formatted_prompt("  ", loader=loader)

    def test_invalid_project_rejected_by_context_layer(self):
        with self.assertRaises(ContextBuildError):
            build_ai_context("nope", self.prepo, self.rrepo)

    def test_project_context_reaches_model(self):
        ctx = build_ai_context(self.project.project_id, self.prepo, self.rrepo)
        prompt = format_prompt_context(ctx, "When does foundation start?")
        loader, model, tok = fake_loader_factory()
        ask_illam_with_formatted_prompt(prompt, loader=loader)
        sent = tok.apply_chat_template.call_args[0][0][0]["content"]
        self.assertIn("Kumar House", sent)
        self.assertIn("When does foundation start?", sent)

    def test_successful_mocked_inference_returns_answer_and_version(self):
        loader, _, _ = fake_loader_factory(answer="Test answer", version="V2")
        result = ask_illam_with_formatted_prompt("some prompt", loader=loader)
        self.assertEqual(result, {"answer": "Test answer", "model_version": "V2"})

    def test_model_initialized_once_and_reused(self):
        calls = {"n": 0}
        base, _, _ = fake_loader_factory()
        def counting():
            calls["n"] += 1
            return base()
        ask_illam_with_formatted_prompt("a", loader=counting)
        ask_illam_with_formatted_prompt("b", loader=counting)
        self.assertEqual(calls["n"], 1)

    def test_loader_failure_becomes_safe_service_error(self):
        def broken():
            raise RuntimeError("boom /secret/path")
        with self.assertRaises(AIServiceError):
            ask_illam_with_formatted_prompt("x", loader=broken)

    def test_v1_fallback_used_when_v2_missing(self):
        # No torch installed here, so exercise the fallback ordering logic directly.
        order = []
        original = illam_ai._load_from
        def fake_load(path, version):
            order.append(version)
            if version == "V2":
                raise AIServiceError("v2 missing")
            return _LoadedModel(model=MagicMock(), tokenizer=MagicMock(), model_version=version)
        illam_ai._load_from = fake_load
        try:
            import types, sys as _s
            for name in ("torch", "peft"):
                _s.modules.setdefault(name, types.ModuleType(name))
            tf = _s.modules.setdefault("transformers", types.ModuleType("transformers"))
            tf.AutoModelForCausalLM = tf.AutoTokenizer = object
            _s.modules["peft"].PeftModel = object
            loaded = illam_ai._default_loader()
        finally:
            illam_ai._load_from = original
        self.assertEqual(order, ["V2", "V1 (fallback)"])
        self.assertEqual(loaded.model_version, "V1 (fallback)")

    def test_service_source_never_writes_or_trains(self):
        src = Path(illam_ai.__file__).read_text()
        for token in (".train(", ".save_pretrained(", "Trainer(", "backward()"):
            self.assertNotIn(token, src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
