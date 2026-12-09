"""Orchestrates metrics -> prompt -> provider -> validation for each use case."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from . import prompts
from .client import LLMProvider, LLMProviderError
from .config import DEFAULT_MAX_CONTEXT_CHARS
from .metrics import (
    DEFAULT_AVERAGE_SPEED_KMH,
    known_ids,
    period_metrics,
    plan_metrics,
    vehicle_facts,
)
from .validation import ValidationReport, validate_answer

Result = Mapping[str, Any]
MAX_ATTEMPTS = 2


class UnknownVehicleError(LookupError):
    """The requested vehicle is not part of the optimization result."""


class InvalidAnswerError(LLMProviderError):
    """The model kept citing IDs that do not exist in the data."""

    def __init__(self, unknown_ids: list[str]) -> None:
        self.unknown_ids = unknown_ids
        super().__init__(
            "A resposta da LLM citou IDs inexistentes nos dados mesmo após nova "
            f"tentativa: {', '.join(unknown_ids)}."
        )


@dataclass(frozen=True)
class LLMAnswer:
    content: str
    validation: ValidationReport
    attempts: int
    provider: str
    model: str
    metrics: dict[str, Any] | None = None


class LLMService:
    def __init__(
        self,
        provider: LLMProvider,
        *,
        max_context_chars: int = DEFAULT_MAX_CONTEXT_CHARS,
    ) -> None:
        self.provider = provider
        self.max_context_chars = max_context_chars

    # -- use cases ---------------------------------------------------------

    def driver_instructions(
        self,
        result: Result,
        *,
        vehicle_id: str | None = None,
        average_speed_kmh: float = DEFAULT_AVERAGE_SPEED_KMH,
    ) -> LLMAnswer:
        routes = list(result["rotas"])
        if vehicle_id is not None:
            routes = [r for r in routes if r["veiculo_id"] == vehicle_id]
            if not routes:
                raise UnknownVehicleError(
                    f"Veículo {vehicle_id!r} não possui rota neste resultado."
                )
        context = {
            "status": result["status"],
            "executavel": bool(result["executavel"]),
            "deposito": {"id": result["deposito"]["id"], "nome": result["deposito"]["nome"]},
            "velocidade_media_considerada_kmh": average_speed_kmh,
            "veiculos": [vehicle_facts(r, average_speed_kmh) for r in routes],
        }
        prompt = prompts.driver_instructions_prompt(
            context, max_chars=self.max_context_chars
        )
        # Validate against the routes actually sent to the model, so a
        # vehicle-specific answer cannot cite other vehicles' IDs.
        return self._run(prompt, [{**result, "rotas": routes}], metrics=None)

    def efficiency_report(
        self,
        results: Sequence[Result],
        *,
        labels: Sequence[str] | None = None,
        average_speed_kmh: float = DEFAULT_AVERAGE_SPEED_KMH,
    ) -> LLMAnswer:
        weekly = len(results) > 1
        metrics = period_metrics(results, labels=labels, average_speed_kmh=average_speed_kmh)
        context = {"periodo": "semanal" if weekly else "diario", **metrics}
        prompt = prompts.efficiency_report_prompt(
            context, weekly=weekly, max_chars=self.max_context_chars
        )
        return self._run(prompt, results, metrics=metrics)

    def improvement_suggestions(
        self,
        results: Sequence[Result],
        *,
        labels: Sequence[str] | None = None,
        average_speed_kmh: float = DEFAULT_AVERAGE_SPEED_KMH,
    ) -> LLMAnswer:
        metrics = period_metrics(results, labels=labels, average_speed_kmh=average_speed_kmh)
        prompt = prompts.improvement_prompt(metrics, max_chars=self.max_context_chars)
        return self._run(prompt, results, metrics=metrics)

    def ask(
        self,
        result: Result,
        question: str,
        *,
        average_speed_kmh: float = DEFAULT_AVERAGE_SPEED_KMH,
    ) -> LLMAnswer:
        context = plan_metrics(result, average_speed_kmh=average_speed_kmh)
        context["veiculos"] = [vehicle_facts(r, average_speed_kmh) for r in result["rotas"]]
        prompt = prompts.question_prompt(
            context, question, max_chars=self.max_context_chars
        )
        return self._run(prompt, [result], metrics=None)

    # -- shared pipeline ---------------------------------------------------

    def _run(
        self,
        prompt: prompts.Prompt,
        results: Sequence[Result],
        *,
        metrics: dict[str, Any] | None,
    ) -> LLMAnswer:
        ids = known_ids(results)
        allowed = set().union(*ids.values())
        user = prompt.user
        for attempt in range(1, MAX_ATTEMPTS + 1):
            text = self.provider.generate(system=prompt.system, prompt=user)
            report = validate_answer(text, allowed_ids=allowed, context=prompt.context)
            if report.ok:
                return LLMAnswer(
                    content=text,
                    validation=report,
                    attempts=attempt,
                    provider=self.provider.name,
                    model=self.provider.model,
                    metrics=metrics,
                )
            user = prompt.user + prompts.RETRY_NOTE.format(
                ids=", ".join(report.ids_desconhecidos),
                permitidos=", ".join(sorted(allowed)),
            )
        raise InvalidAnswerError(report.ids_desconhecidos)
