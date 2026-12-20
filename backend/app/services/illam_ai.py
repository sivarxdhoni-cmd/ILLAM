"""
ILLAM Backend - AI Service Layer
backend/app/services/illam_ai.py

*** MODEL INFERENCE NOT VERIFIED IN THIS SANDBOX *** - no torch/
transformers/peft installed here, no GPU, no access to the actual
Qwen3-1.7B + illam-qwen3 LoRA files (those live on the Windows machine
at outputs/illam-qwen3). This file is written to load real files at
inference time; see tests/test_illam_ai.py for what IS actually
verified here (integration wiring, via a mocked model loader).

Design: model loading is fully separated from generation logic (Task 3),
via a lazy-loaded singleton + injectable loader function, so:
  - the FastAPI endpoint never touches transformers/peft/torch directly
  - tests can substitute a fake loader/model without a real GPU
  - swapping in RAG/DB retrieval later means adding a new layer BEFORE
    this function is called, not changing this file
"""

import os
from dataclasses import dataclass
from typing import Callable, Optional

BASE_MODEL_NAME = os.environ.get("ILLAM_BASE_MODEL_PATH", "Qwen/Qwen3-1.7B")
V2_ADAPTER_PATH = os.environ.get("ILLAM_V2_ADAPTER_PATH", "illam-qwen3-v2/final_adapter")
V1_ADAPTER_PATH = os.environ.get("ILLAM_V1_ADAPTER_PATH", r"C:\Users\sivar\OneDrive\Desktop\illam\outputs\illam-qwen3")
DEVICE = os.environ.get("ILLAM_DEVICE", "cpu")
MAX_NEW_TOKENS = int(os.environ.get("ILLAM_MAX_NEW_TOKENS", "400"))
TEMPERATURE = float(os.environ.get("ILLAM_TEMPERATURE", "0.7"))
TOP_P = float(os.environ.get("ILLAM_TOP_P", "0.9"))
ADAPTER_PATH = V1_ADAPTER_PATH  # kept for backward compatibility with existing ask_illam() callers

SYSTEM_PROMPT = (
    "You are ILLAM, a construction assistant for homeowners and professionals "
    "in Tamil Nadu. Answer in the same language/mix (Tamil, English, or "
    "Tanglish) as the user's question. Be clear and practical. "
    "You do NOT have access to live supplier prices, live material "
    "availability, live engineer/labour availability, or real-time data of "
    "any kind - never invent specific prices, names, or availability status. "
    "If asked for that, say it must be checked on the ILLAM platform."
)


class AIServiceError(Exception):
    """Raised for any model load or generation failure - the router
    converts this to a safe HTTP error, never a raw stack trace."""


@dataclass
class _LoadedModel:
    model: object
    tokenizer: object
    model_version: str = "V1"


_loaded: Optional[_LoadedModel] = None


def _load_from(adapter_path: str, version: str) -> _LoadedModel:
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    if not os.path.isdir(adapter_path):
        raise AIServiceError(f"{version} adapter not found at {adapter_path}")
    tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL_NAME)
    base_model = AutoModelForCausalLM.from_pretrained(BASE_MODEL_NAME, torch_dtype=torch.float32, device_map=DEVICE)
    model = PeftModel.from_pretrained(base_model, adapter_path)  # read-only; never writes to adapter_path
    model.eval()
    return _LoadedModel(model=model, tokenizer=tokenizer, model_version=version)


def _default_loader() -> _LoadedModel:
    """PRIMARY_MODEL=V2. Simple, single-step fallback to V1 if V2 fails
    to load (Task 8) - never retrains, never modifies either adapter."""
    try:
        import torch  # noqa: F401
        from peft import PeftModel  # noqa: F401
        from transformers import AutoModelForCausalLM, AutoTokenizer  # noqa: F401
    except ImportError as exc:
        raise AIServiceError(
            "AI dependencies (torch/transformers/peft) are not installed. "
            "Run: pip install -r backend/requirements-ai.txt"
        ) from exc

    try:
        return _load_from(V2_ADAPTER_PATH, "V2")
    except AIServiceError:
        try:
            return _load_from(V1_ADAPTER_PATH, "V1 (fallback)")
        except AIServiceError as exc:
            raise AIServiceError(f"Both V2 and V1 adapters failed to load: {exc}") from exc


def get_model(loader: Callable[[], _LoadedModel] = _default_loader) -> _LoadedModel:
    """Lazy singleton. `loader` is injectable purely for testing -
    production code never passes it, so it always uses _default_loader."""
    global _loaded
    if _loaded is None:
        try:
            _loaded = loader()
        except AIServiceError:
            raise
        except Exception as exc:  # noqa: BLE001 - never let a raw load error escape
            raise AIServiceError(f"Model load failed: {exc}") from exc
    return _loaded


def reset_model_cache() -> None:
    """Test-only helper so each test gets a fresh (mocked) load."""
    global _loaded
    _loaded = None


def ask_illam(message: str, loader: Callable[[], _LoadedModel] = _default_loader) -> str:
    """Task 3: the one exposed function. Takes a raw user message
    (Tamil/Tanglish/English), returns only the generated answer string.
    Never returns fabricated live data - that constraint lives in
    SYSTEM_PROMPT and is a training/prompting concern, not something
    this function can enforce mechanically; it is not re-validated here.
    """
    if not message or not message.strip():
        raise AIServiceError("message must not be empty")

    loaded = get_model(loader)

    try:
        # torch is only needed for the no_grad() context around real
        # generation; a mocked model/tokenizer (used in tests) doesn't
        # need it, so this degrades gracefully rather than requiring
        # torch just to exercise the wiring around a fake model.
        try:
            import torch
            no_grad_ctx = torch.no_grad()
        except (ImportError, AttributeError):
            from contextlib import nullcontext
            no_grad_ctx = nullcontext()

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": message.strip()},
        ]
        prompt = loaded.tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        inputs = loaded.tokenizer(prompt, return_tensors="pt")

        with no_grad_ctx:
            output_ids = loaded.model.generate(
                **inputs,
                max_new_tokens=400,
                do_sample=False,
            )

        generated = loaded.tokenizer.decode(
            output_ids[0][len(inputs["input_ids"][0]):], skip_special_tokens=True
        )
        return generated.strip()
    except AIServiceError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise AIServiceError(f"Generation failed: {exc}") from exc


def ask_illam_with_prompt(full_prompt: str, loader: Callable[[], _LoadedModel] = _default_loader):
    """Day 18: generation entry point for Day 17's pre-formatted context
    prompt (SYSTEM RULES/PROJECT/SCHEDULE/RESOURCE/ASSIGNMENT/USER QUESTION
    already assembled) - does not re-wrap with the old flat SYSTEM_PROMPT.
    Returns (answer, model_version)."""
    if not full_prompt or not full_prompt.strip():
        raise AIServiceError("prompt must not be empty")

    loaded = get_model(loader)
    try:
        try:
            import torch
            no_grad_ctx = torch.no_grad()
        except (ImportError, AttributeError):
            from contextlib import nullcontext
            no_grad_ctx = nullcontext()

        messages = [{"role": "user", "content": full_prompt}]
        prompt = loaded.tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = loaded.tokenizer(prompt, return_tensors="pt")

        with no_grad_ctx:
            output_ids = loaded.model.generate(
                **inputs, max_new_tokens=MAX_NEW_TOKENS, do_sample=True,
                temperature=TEMPERATURE, top_p=TOP_P, repetition_penalty=1.1,
            )
        answer = loaded.tokenizer.decode(
            output_ids[0][len(inputs["input_ids"][0]):], skip_special_tokens=True
        ).strip()
        return answer, loaded.model_version
    except AIServiceError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise AIServiceError(f"Generation failed: {exc}") from exc


def ask_illam_with_formatted_prompt(
    formatted_prompt: str, loader: Callable[[], _LoadedModel] = _default_loader
) -> dict:
    """Day 18: generation entry point for Day 17's pre-formatted prompt
    (SYSTEM RULES/PROJECT/SCHEDULE/RESOURCE/ASSIGNMENT/USER QUESTION).
    Returns {answer, model_version} - never bypasses the context layer,
    since callers must build `formatted_prompt` via format_prompt_context."""
    if not formatted_prompt or not formatted_prompt.strip():
        raise AIServiceError("formatted_prompt must not be empty")

    loaded = get_model(loader)
    try:
        try:
            import torch
            no_grad_ctx = torch.no_grad()
        except (ImportError, AttributeError):
            from contextlib import nullcontext
            no_grad_ctx = nullcontext()

        messages = [{"role": "user", "content": formatted_prompt.strip()}]
        prompt = loaded.tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = loaded.tokenizer(prompt, return_tensors="pt")

        with no_grad_ctx:
            output_ids = loaded.model.generate(
                **inputs, max_new_tokens=MAX_NEW_TOKENS, do_sample=TEMPERATURE > 0,
                temperature=TEMPERATURE if TEMPERATURE > 0 else None, top_p=TOP_P,
            )
        answer = loaded.tokenizer.decode(
            output_ids[0][len(inputs["input_ids"][0]):], skip_special_tokens=True
        ).strip()
        return {"answer": answer, "model_version": loaded.model_version}
    except AIServiceError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise AIServiceError(f"Generation failed: {exc}") from exc
