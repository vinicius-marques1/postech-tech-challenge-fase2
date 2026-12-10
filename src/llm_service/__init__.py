"""LLM integration: prompts, deterministic metrics, provider client and validation."""

from .client import (
    GeminiProvider,
    LLMError,
    LLMNotConfiguredError,
    LLMProvider,
    LLMProviderError,
    LLMUnavailableError,
    build_provider,
)
from .config import LLMSettings, settings_from_env
from .metrics import nearest_neighbor_baseline, period_metrics, plan_metrics
from .prompts import ContextTooLargeError
from .service import InvalidAnswerError, LLMAnswer, LLMService, UnknownVehicleError

__all__ = [
    "ContextTooLargeError",
    "GeminiProvider",
    "InvalidAnswerError",
    "LLMAnswer",
    "LLMError",
    "LLMNotConfiguredError",
    "LLMProvider",
    "LLMProviderError",
    "LLMService",
    "LLMSettings",
    "LLMUnavailableError",
    "UnknownVehicleError",
    "build_provider",
    "nearest_neighbor_baseline",
    "period_metrics",
    "plan_metrics",
    "settings_from_env",
]
