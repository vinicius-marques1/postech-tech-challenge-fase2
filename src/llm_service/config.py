"""Environment-based settings for the LLM service."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_PROVIDER = "gemini"
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash"
DEFAULT_TIMEOUT_S = 60.0
DEFAULT_MAX_CONTEXT_CHARS = 60_000
DEFAULT_MAX_OUTPUT_TOKENS = 8192
# Gemini counts "thinking" tokens in max_output_tokens; "low" keeps answers
# complete and fast. Use an empty value to keep the model default.
DEFAULT_THINKING_LEVEL = "low"
DEFAULT_TEMPERATURE = 0.2


@dataclass(frozen=True)
class LLMSettings:
    provider: str = DEFAULT_PROVIDER
    api_key: str | None = None
    model: str = DEFAULT_GEMINI_MODEL
    timeout_s: float = DEFAULT_TIMEOUT_S
    max_context_chars: int = DEFAULT_MAX_CONTEXT_CHARS
    max_output_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS
    temperature: float = DEFAULT_TEMPERATURE
    thinking_level: str | None = DEFAULT_THINKING_LEVEL

    @property
    def configured(self) -> bool:
        return bool(self.api_key)


def load_dotenv_if_available(path: str | Path | None = None) -> None:
    """Load a local ``.env`` without overriding variables already exported."""
    try:
        from dotenv import load_dotenv
    except ImportError:  # python-dotenv is part of the optional ``api`` extra.
        return
    load_dotenv(path, override=False)


def settings_from_env() -> LLMSettings:
    """Read LLM settings from environment variables (``.env`` is loaded first)."""
    load_dotenv_if_available()
    return LLMSettings(
        provider=os.getenv("LLM_PROVIDER", DEFAULT_PROVIDER).strip().lower(),
        api_key=(os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or None),
        model=os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip(),
        timeout_s=_positive_float("LLM_TIMEOUT_S", DEFAULT_TIMEOUT_S),
        max_context_chars=int(
            _positive_float("LLM_MAX_CONTEXT_CHARS", DEFAULT_MAX_CONTEXT_CHARS)
        ),
        max_output_tokens=int(
            _positive_float("LLM_MAX_OUTPUT_TOKENS", DEFAULT_MAX_OUTPUT_TOKENS)
        ),
        temperature=float(os.getenv("LLM_TEMPERATURE", DEFAULT_TEMPERATURE)),
        thinking_level=(
            os.getenv("LLM_THINKING_LEVEL", DEFAULT_THINKING_LEVEL).strip().lower() or None
        ),
    )


def _positive_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    value = float(raw)
    if value <= 0:
        raise ValueError(f"{name} deve ser maior que zero.")
    return value
