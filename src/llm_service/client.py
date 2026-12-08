"""LLM provider interface and the Gemini implementation.

Every provider exposes a single ``generate(system=..., prompt=...)`` call that
returns plain text. Callers depend only on :class:`LLMProvider` and the error
types below, so the provider can be swapped (or faked in tests) without
touching prompts, metrics or the HTTP layer.
"""

from __future__ import annotations

from typing import Protocol

from .config import LLMSettings


class LLMError(Exception):
    """Base class for LLM failures that the API maps to HTTP errors."""


class LLMNotConfiguredError(LLMError):
    """The provider has no API key or is unknown."""


class LLMUnavailableError(LLMError):
    """Timeout, rate limit, network failure or provider-side (5xx) error."""


class LLMProviderError(LLMError):
    """The provider rejected the request or returned an unusable answer."""


class LLMProvider(Protocol):
    name: str
    model: str

    def generate(self, *, system: str, prompt: str) -> str:
        """Return the model's text answer or raise an :class:`LLMError`."""
        ...


class GeminiProvider:
    """Google Gemini via the official ``google-genai`` SDK."""

    name = "gemini"

    def __init__(self, settings: LLMSettings, *, client: object | None = None) -> None:
        if not settings.api_key and client is None:
            raise LLMNotConfiguredError(
                "GEMINI_API_KEY não configurada. Defina a chave no arquivo .env."
            )
        self.model = settings.model
        self._settings = settings
        self._client = client

    def _get_client(self):
        if self._client is None:
            from google import genai
            from google.genai import types

            self._client = genai.Client(
                api_key=self._settings.api_key,
                http_options=types.HttpOptions(
                    timeout=int(self._settings.timeout_s * 1000),
                    # One retry at most keeps the endpoint latency bounded.
                    retry_options=types.HttpRetryOptions(attempts=2),
                ),
            )
        return self._client

    def generate(self, *, system: str, prompt: str) -> str:
        from google.genai import errors, types

        thinking = (
            types.ThinkingConfig(thinking_level=self._settings.thinking_level.upper())
            if self._settings.thinking_level
            else None
        )
        config = types.GenerateContentConfig(
            system_instruction=system,
            temperature=self._settings.temperature,
            max_output_tokens=self._settings.max_output_tokens,
            thinking_config=thinking,
        )
        try:
            response = self._get_client().models.generate_content(
                model=self.model, contents=prompt, config=config
            )
        except errors.APIError as exc:
            code = getattr(exc, "code", None) or 0
            if code in (429, 500, 502, 503, 504):
                raise LLMUnavailableError(
                    f"Provedor Gemini indisponível (HTTP {code}). Tente novamente."
                ) from exc
            raise LLMProviderError(
                f"Provedor Gemini recusou a requisição (HTTP {code}): {exc.message}"
            ) from exc
        except Exception as exc:  # network errors and timeouts from httpx/httpx2
            if "timeout" in type(exc).__name__.lower():
                raise LLMUnavailableError(
                    "Tempo limite excedido ao consultar o provedor Gemini "
                    f"({self._settings.timeout_s:g} s)."
                ) from exc
            raise LLMUnavailableError(
                f"Falha de comunicação com o provedor Gemini: {type(exc).__name__}."
            ) from exc

        finish = _finish_reason(response)
        if finish == "MAX_TOKENS":
            raise LLMProviderError(
                "A resposta do Gemini foi truncada pelo limite de tokens "
                f"({self._settings.max_output_tokens}). Aumente LLM_MAX_OUTPUT_TOKENS "
                "ou reduza LLM_THINKING_LEVEL."
            )
        if finish not in (None, "STOP", "FINISH_REASON_UNSPECIFIED"):
            raise LLMProviderError(f"O Gemini interrompeu a resposta (motivo: {finish}).")
        text = (getattr(response, "text", None) or "").strip()
        if not text:
            raise LLMProviderError("O provedor Gemini retornou uma resposta vazia.")
        return text


def _finish_reason(response: object) -> str | None:
    candidates = getattr(response, "candidates", None) or []
    if not candidates:
        return None
    reason = getattr(candidates[0], "finish_reason", None)
    if reason is None:
        return None
    return str(getattr(reason, "value", reason)).upper()


def build_provider(settings: LLMSettings) -> LLMProvider:
    """Instantiate the provider named in the settings."""
    if settings.provider == "gemini":
        return GeminiProvider(settings)
    raise LLMNotConfiguredError(f"Provedor de LLM desconhecido: {settings.provider!r}.")
