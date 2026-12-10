"""HTTP endpoints for the LLM features (instructions, reports, suggestions, Q&A)."""

from __future__ import annotations

from collections.abc import Callable
from functools import lru_cache
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from llm_service import (
    ContextTooLargeError,
    LLMAnswer,
    LLMNotConfiguredError,
    LLMProviderError,
    LLMService,
    LLMUnavailableError,
    UnknownVehicleError,
    build_provider,
    settings_from_env,
)

from .schemas import (
    DriverInstructionsRequestSchema,
    EfficiencyReportRequestSchema,
    ImprovementSuggestionsRequestSchema,
    LLMResponseSchema,
    LLMValidationSchema,
    PeriodMetricsSchema,
    QuestionRequestSchema,
)

router = APIRouter(prefix="/api/v1/llm", tags=["llm"])

_ERROR_RESPONSES = {
    404: {"description": "veiculo_id não encontrado no resultado."},
    413: {"description": "Contexto excede o limite configurado (LLM_MAX_CONTEXT_CHARS)."},
    502: {"description": "Provedor recusou a requisição ou a resposta falhou na validação."},
    503: {"description": "LLM não configurada, tempo limite excedido ou provedor indisponível."},
}


@lru_cache(maxsize=1)
def build_llm_service() -> LLMService:
    """Build the service once from environment settings (``.env`` included)."""
    settings = settings_from_env()
    return LLMService(
        build_provider(settings), max_context_chars=settings.max_context_chars
    )


def get_llm_service() -> LLMService:
    """FastAPI dependency; tests replace it via ``app.dependency_overrides``."""
    try:
        return build_llm_service()
    except LLMNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


ServiceDep = Annotated[LLMService, Depends(get_llm_service)]


def _call(fn: Callable[[], LLMAnswer]) -> LLMResponseSchema:
    try:
        answer = fn()
    except UnknownVehicleError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ContextTooLargeError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except (LLMUnavailableError, LLMNotConfiguredError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except LLMProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return LLMResponseSchema(
        conteudo=answer.content,
        provedor=answer.provider,
        modelo=answer.model,
        validacao=LLMValidationSchema(
            ids_citados=answer.validation.ids_citados,
            ids_desconhecidos=answer.validation.ids_desconhecidos,
            numeros_sem_correspondencia=answer.validation.numeros_sem_correspondencia,
            tentativas=answer.attempts,
        ),
        metricas=(
            PeriodMetricsSchema.model_validate(answer.metrics) if answer.metrics else None
        ),
    )


@router.post(
    "/driver-instructions", response_model=LLMResponseSchema, responses=_ERROR_RESPONSES
)
def driver_instructions(
    request: DriverInstructionsRequestSchema, service: ServiceDep
) -> LLMResponseSchema:
    """Instruções passo a passo por motorista/veículo."""
    return _call(
        lambda: service.driver_instructions(
            request.resultado.model_dump(mode="json"),
            vehicle_id=request.veiculo_id,
            average_speed_kmh=request.velocidade_media_kmh,
        )
    )


@router.post(
    "/efficiency-report", response_model=LLMResponseSchema, responses=_ERROR_RESPONSES
)
def efficiency_report(
    request: EfficiencyReportRequestSchema, service: ServiceDep
) -> LLMResponseSchema:
    """Relatório de eficiência diário (1 resultado) ou semanal (2 a 7 resultados)."""
    return _call(
        lambda: service.efficiency_report(
            [r.model_dump(mode="json") for r in request.resultados],
            labels=request.rotulos,
            average_speed_kmh=request.velocidade_media_kmh,
        )
    )


@router.post(
    "/improvement-suggestions",
    response_model=LLMResponseSchema,
    responses=_ERROR_RESPONSES,
)
def improvement_suggestions(
    request: ImprovementSuggestionsRequestSchema, service: ServiceDep
) -> LLMResponseSchema:
    """Sugestões de melhoria logística a partir dos padrões das rotas."""
    return _call(
        lambda: service.improvement_suggestions(
            [r.model_dump(mode="json") for r in request.resultados],
            labels=request.rotulos,
            average_speed_kmh=request.velocidade_media_kmh,
        )
    )


@router.post("/ask", response_model=LLMResponseSchema, responses=_ERROR_RESPONSES)
def ask(request: QuestionRequestSchema, service: ServiceDep) -> LLMResponseSchema:
    """Pergunta em linguagem natural sobre as rotas e entregas."""
    return _call(
        lambda: service.ask(
            request.resultado.model_dump(mode="json"),
            request.pergunta,
            average_speed_kmh=request.velocidade_media_kmh,
        )
    )
