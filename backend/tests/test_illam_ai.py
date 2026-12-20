"""
tests/test_illam_ai.py - Day 12

Mocks the model loader (no GPU/torch/transformers here). Verifies:
  - ask_illam() request/response shape via a fake loader
  - empty message handling
  - AI service error handling (load failure -> AIServiceError, never a raw crash)
  - the service never writes to the adapter path (i.e. never "retrains")

*** INTEGRATION VERIFIED, NOT MODEL-INFERENCE VERIFIED *** - these tests
prove the wiring (service <-> router <-> mocked model) is correct. They
do NOT prove the real Qwen3-1.7B + illam-qwen3 adapter produces good
answers - that requires the actual files on the Windows machine.
"""

import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.illam_ai import AIServiceError, ask_illam, reset_model_cache, _LoadedModel


def _fake_loader_factory(answer_text="Cement select panna ISI mark check pannunga."):
    """Builds a fake loader whose fake model/tokenizer produce a known,
    deterministic answer - lets us assert exact request/response shape."""
    fake_tokenizer = MagicMock()
    fake_tokenizer.apply_chat_template.return_value = "PROMPT"
    fake_tokenizer.return_value = {"input_ids": [[1, 2, 3]]}
    fake_tokenizer.decode.return_value = answer_text

    fake_model = MagicMock()
    fake_model.generate.return_value = [[1, 2, 3, 4, 5]]

    def loader():
        return _LoadedModel(model=fake_model, tokenizer=fake_tokenizer)

    return loader, fake_model, fake_tokenizer


class TestAskIllamShape(unittest.TestCase):
    def setUp(self):
        reset_model_cache()

    def test_returns_plain_string_answer(self):
        loader, _, _ = _fake_loader_factory("Test answer")
        result = ask_illam("Cement quality epadi check panradhu?", loader=loader)
        self.assertIsInstance(result, str)
        self.assertEqual(result, "Test answer")

    def test_calls_generate_with_tokenized_prompt(self):
        loader, fake_model, fake_tokenizer = _fake_loader_factory()
        ask_illam("test", loader=loader)
        fake_tokenizer.apply_chat_template.assert_called_once()
        fake_model.generate.assert_called_once()


class TestEmptyMessageHandling(unittest.TestCase):
    def setUp(self):
        reset_model_cache()

    def test_empty_string_raises(self):
        loader, _, _ = _fake_loader_factory()
        with self.assertRaises(AIServiceError):
            ask_illam("", loader=loader)

    def test_whitespace_only_raises(self):
        loader, _, _ = _fake_loader_factory()
        with self.assertRaises(AIServiceError):
            ask_illam("   ", loader=loader)


class TestServiceErrorHandling(unittest.TestCase):
    def setUp(self):
        reset_model_cache()

    def test_loader_failure_raises_ai_service_error_not_raw_exception(self):
        def broken_loader():
            raise RuntimeError("simulated model load failure")

        with self.assertRaises(AIServiceError):
            ask_illam("hello", loader=broken_loader)

    def test_generation_failure_raises_ai_service_error(self):
        fake_tokenizer = MagicMock()
        fake_tokenizer.apply_chat_template.return_value = "PROMPT"
        fake_tokenizer.side_effect = RuntimeError("tokenize failed")

        def loader():
            return _LoadedModel(model=MagicMock(), tokenizer=fake_tokenizer)

        with self.assertRaises(AIServiceError):
            ask_illam("hello", loader=loader)

    def test_model_load_only_happens_once_then_cached(self):
        """Confirms the singleton pattern - loader is called once even
        across multiple ask_illam calls, matching "keep model loading
        separate from business logic" (load once, reuse)."""
        call_count = {"n": 0}
        loader, _, _ = _fake_loader_factory()

        def counting_loader():
            call_count["n"] += 1
            return loader()

        ask_illam("first", loader=counting_loader)
        ask_illam("second", loader=counting_loader)
        self.assertEqual(call_count["n"], 1)


class TestModelNotRetrained(unittest.TestCase):
    """Task: 'model is not retrained' - this service must never call any
    training/save API. Verified statically: the module's source contains
    no references to training or checkpoint-writing calls."""

    def test_service_source_contains_no_training_calls(self):
        source = Path(__file__).resolve().parents[1].joinpath(
            "app", "services", "illam_ai.py"
        ).read_text()
        forbidden = [".train(", ".save_pretrained(", "Trainer(", "optim.", "backward()"]
        for token in forbidden:
            self.assertNotIn(token, source, f"illam_ai.py must never call {token} - that would retrain/modify the model")

    def test_default_loader_only_reads_adapter_path_never_writes(self):
        source = Path(__file__).resolve().parents[1].joinpath(
            "app", "services", "illam_ai.py"
        ).read_text()
        # PeftModel.from_pretrained is read-only; nothing in this file
        # should call save_pretrained on the adapter or base model.
        self.assertIn("PeftModel.from_pretrained", source)
        self.assertNotIn("save_pretrained", source)


if __name__ == "__main__":
    unittest.main(verbosity=2)
