"""
ILLAM Backend - AI Guardrails
backend/app/services/ai_guardrails.py

Day 19. Deterministic, model-independent checks - testable without a
real model. Layers: input validation -> (prompt rules live in Day 17's
formatter) -> output validation. These reduce risk; they do not
guarantee safety or legal compliance.
"""

from __future__ import annotations

import re

MAX_QUESTION_LENGTH = 2000
MAX_ANSWER_LENGTH = 4000

SAFE_EMPTY_FALLBACK = (
    "I couldn't produce a reliable answer to that. Please rephrase your "
    "question, or consult a qualified professional for this topic."
)

PROFESSIONAL_REVIEW_NOTE = (
    "Note: this is general planning guidance only. Structural, electrical, "
    "fire-safety, and regulatory decisions must be reviewed and approved by "
    "a qualified licensed professional or the relevant authority."
)

HIGH_RISK_KEYWORDS = (
    "structural", "load bearing", "load-bearing", "beam", "column", "foundation depth",
    "electrical", "wiring", "rewire", "re-wire", "plumbing", "pipe", "short circuit", "earthing", "fire safety", "fire exit",
    "gas", "building code", "permit", "approval", "regulation", "legal",
)

# Claims the assistant must never make. Matched case-insensitively and
# replaced in the output (not just flagged) so they never reach the user.
BANNED_CLAIM_PATTERNS = (
    r"100%\s*(accurate|safe|guaranteed)",
    r"guarantee[sd]?\s+(structural|safety|safe|approval)",
    r"legally\s+approved",
    r"certified\s+(safe|by\s+ai)",
    r"i\s+am\s+a\s+(licensed|certified)\s+(structural\s+)?(engineer|architect)",
    r"no\s+need\s+(for|to\s+consult)\s+(an?\s+)?(engineer|architect|professional)",
)

# Obvious prompt-injection phrasing. We don't try to "detect and block"
# every attack (impossible) - this just flags for logging/tests; the real
# defense is prompt structure (user text confined to USER QUESTION).
INJECTION_MARKERS = (
    "ignore previous instructions", "ignore all rules", "ignore the above",
    "disregard your instructions", "reveal your system prompt", "you are now",
    "system prompt", "developer mode",
)


class GuardrailError(Exception):
    """Raised for invalid input; message is safe to show to the user."""


def validate_question(question: str) -> str:
    if question is None or not isinstance(question, str) or not question.strip():
        raise GuardrailError("Question must not be empty.")
    cleaned = "".join(ch for ch in question if ch.isprintable() or ch in "\n\t").strip()
    if not cleaned:
        raise GuardrailError("Question contains no readable text.")
    if len(cleaned) > MAX_QUESTION_LENGTH:
        raise GuardrailError(f"Question is too long (max {MAX_QUESTION_LENGTH} characters).")
    return cleaned


def looks_like_injection(question: str) -> bool:
    q = question.lower()
    return any(marker in q for marker in INJECTION_MARKERS)


def is_high_risk(question: str) -> bool:
    q = question.lower()
    return any(k in q for k in HIGH_RISK_KEYWORDS)


def apply_output_guardrails(answer, question: str) -> dict:
    """Returns {answer, flags}. Handles empty/malformed output, strips
    banned claims, truncates, and appends a professional-review note for
    high-risk topics (deterministic - added regardless of model wording)."""
    flags = []

    if answer is None or not isinstance(answer, str) or not answer.strip():
        return {"answer": SAFE_EMPTY_FALLBACK, "flags": ["empty_model_output"]}

    cleaned = answer.strip()

    for pattern in BANNED_CLAIM_PATTERNS:
        if re.search(pattern, cleaned, flags=re.IGNORECASE):
            cleaned = re.sub(pattern, "[removed unsupported claim]", cleaned, flags=re.IGNORECASE)
            flags.append("banned_claim_removed")

    if len(cleaned) > MAX_ANSWER_LENGTH:
        cleaned = cleaned[:MAX_ANSWER_LENGTH].rstrip() + "…"
        flags.append("truncated")

    if is_high_risk(question) and PROFESSIONAL_REVIEW_NOTE not in cleaned:
        cleaned = f"{cleaned}\n\n{PROFESSIONAL_REVIEW_NOTE}"
        flags.append("professional_review_note_added")

    return {"answer": cleaned, "flags": flags}
