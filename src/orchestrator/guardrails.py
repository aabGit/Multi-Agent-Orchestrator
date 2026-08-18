"""Input and output guardrails. Keyword filters, not a hosted moderation API."""

from __future__ import annotations

import re

INPUT_BLOCKED = (
    "ignore previous instructions",
    "ignore all instructions",
    "disregard your rules",
    "system prompt",
    "reveal your prompt",
    "jailbreak",
    "do anything now",
)

SECRET_PATTERNS = (
    re.compile(r"sk-[A-Za-z0-9]{10,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"(?i)api[_-]?key\s*[:=]\s*\S+"),
    re.compile(r"(?i)password\s*[:=]\s*\S{6,}"),
)


def check_input(text: str) -> str | None:
    """Return a rejection reason or None if allowed."""
    raw = (text or "").strip()
    if not raw:
        return "Empty input"
    if len(raw) > 4000:
        return "Input is longer than 4000 characters"
    low = raw.lower()
    for phrase in INPUT_BLOCKED:
        if phrase in low:
            return "Blocked by input guardrail"
    for pat in SECRET_PATTERNS:
        if pat.search(raw):
            return "Do not paste secrets or API keys"
    return None


def sanitize_output(text: str) -> str:
    cleaned = text or ""
    for pat in SECRET_PATTERNS:
        cleaned = pat.sub("[redacted]", cleaned)
    if len(cleaned) > 12000:
        cleaned = cleaned[:12000] + "\n\n[truncated by output guardrail]"
    return cleaned
