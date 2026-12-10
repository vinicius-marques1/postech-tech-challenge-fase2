"""Pydantic request and response contracts for the route API."""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

MAX_VEHICLES = 10
MAX_DELIVERIES = 30
MAX_GENERATIONS = 200


class PrioritySchema(StrEnum):
    CRITICAL = "critica"
    REGULAR = "regular"


class DepotSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    nome: str = Field(min_length=1)
    lat: float = Field(ge=-90.0, le=90.0)
    lon: float = Field(ge=-180.0, le=180.0)


class DeliverySchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    destino: str = Field(min_length=1)
    lat: float = Field(ge=-90.0, le=90.0)
    lon: float = Field(ge=-180.0, le=180.0)
    demanda_kg: float = Field(gt=0.0, allow_inf_nan=False)
    prioridade: PrioritySchema = PrioritySchema.REGULAR
    descricao_carga: str | None = None


class VehicleSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    nome: str = Field(min_length=1)
    capacidade_max_kg: float = Field(gt=0.0, allow_inf_nan=False)
    autonomia_max_km: float = Field(gt=0.0, allow_inf_nan=False)


class GAParametersSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tamanho_populacao: int = Field(default=100, ge=2, le=100)
    geracoes: int = Field(default=MAX_GENERATIONS, ge=1, le=MAX_GENERATIONS)
    taxa_mutacao: float = Field(default=0.25, ge=0.0, le=1.0)
    taxa_crossover: float = Field(default=0.9, ge=0.0, le=1.0)
    elitismo: int = Field(default=2, ge=0)
    seed: int | None = None

    @model_validator(mode="after")
    def validate_elitism(self) -> GAParametersSchema:
        if self.elitismo >= self.tamanho_populacao:
            raise ValueError("elitismo deve ser menor que tamanho_populacao.")
        return self


class OptimizeRequestSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    deposito: DepotSchema
    veiculos: list[VehicleSchema] = Field(min_length=1, max_length=MAX_VEHICLES)
    entregas: list[DeliverySchema] = Field(max_length=MAX_DELIVERIES)
    fator_distancia_viaria: float = Field(default=1.25, ge=1.0, le=3.0)
    parametros_ag: GAParametersSchema = Field(default_factory=GAParametersSchema)

    @model_validator(mode="after")
    def validate_unique_ids(self) -> OptimizeRequestSchema:
        stop_ids = [self.deposito.id, *(item.id for item in self.entregas)]
        if len(stop_ids) != len(set(stop_ids)):
            raise ValueError("IDs do depósito e das entregas devem ser únicos.")
        vehicle_ids = [item.id for item in self.veiculos]
        if len(vehicle_ids) != len(set(vehicle_ids)):
            raise ValueError("IDs dos veículos devem ser únicos.")
        return self


class ViolationSchema(BaseModel):
    code: str
    veiculo_id: str
    excesso: float
    unidade: str


class DepotResponseSchema(BaseModel):
    id: str
    nome: str
    lat: float
    lon: float


class StopResponseSchema(BaseModel):
    ordem: int
    entrega_id: str
    destino: str
    lat: float
    lon: float
    prioridade: PrioritySchema
    demanda_kg: float
    descricao_carga: str | None = None
    distancia_trecho_km: float
    distancia_acumulada_km: float


class VehicleRouteResponseSchema(BaseModel):
    veiculo_id: str
    veiculo_nome: str
    distancia_km: float
    distancia_retorno_km: float
    autonomia_max_km: float
    carga_total_kg: float
    capacidade_max_kg: float
    violacoes: list[ViolationSchema]
    paradas: list[StopResponseSchema] = Field(max_length=MAX_DELIVERIES)


class SummarySchema(BaseModel):
    distancia_total_km: float
    veiculos_utilizados: int
    total_entregas: int
    entregas_atendidas: int
    entregas_criticas: int
    distancia_ponderada_prioridade_km: float
    restricoes_violadas: list[ViolationSchema]


class OptimizeResponseSchema(BaseModel):
    status: str
    executavel: bool
    deposito: DepotResponseSchema
    fator_distancia_viaria: float
    resumo: SummarySchema
    rotas: list[VehicleRouteResponseSchema] = Field(max_length=MAX_VEHICLES)
    historico_distancia_km: list[float] = Field(max_length=MAX_GENERATIONS + 1)
    geracoes_executadas: int
    tempo_execucao_ms: float

    @model_validator(mode="after")
    def validate_route_limits(self) -> OptimizeResponseSchema:
        # Results sent back to the LLM endpoints obey the same limits as the
        # optimization request, which keeps the metric calculations bounded.
        stops = sum(len(route.paradas) for route in self.rotas)
        if stops > MAX_DELIVERIES:
            raise ValueError(
                f"O resultado tem {stops} paradas; o limite é {MAX_DELIVERIES}."
            )
        return self


class HealthResponseSchema(BaseModel):
    status: str
    llm_configurado: bool
    llm_provedor: str
    llm_modelo: str


# --- LLM endpoints ---------------------------------------------------------

MAX_REPORT_RESULTS = 7


class ReportPeriodSchema(StrEnum):
    DAILY = "diario"
    WEEKLY = "semanal"


class _LLMRequestBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    velocidade_media_kmh: float = Field(
        default=30.0,
        gt=0.0,
        le=120.0,
        description="Velocidade média usada apenas para estimar tempos de deslocamento.",
    )


class DriverInstructionsRequestSchema(_LLMRequestBase):
    resultado: OptimizeResponseSchema
    veiculo_id: str | None = Field(
        default=None, description="Gera instruções só para este veículo."
    )


class _MultiResultRequestBase(_LLMRequestBase):
    resultados: list[OptimizeResponseSchema] = Field(
        min_length=1, max_length=MAX_REPORT_RESULTS
    )
    rotulos: list[str] | None = Field(
        default=None, description="Rótulo de cada resultado, ex.: datas da semana."
    )

    @model_validator(mode="after")
    def validate_labels(self):
        if self.rotulos is not None and len(self.rotulos) != len(self.resultados):
            raise ValueError("rotulos deve ter o mesmo tamanho de resultados.")
        return self


class EfficiencyReportRequestSchema(_MultiResultRequestBase):
    periodo: ReportPeriodSchema = ReportPeriodSchema.DAILY

    @model_validator(mode="after")
    def validate_period(self) -> EfficiencyReportRequestSchema:
        if self.periodo == ReportPeriodSchema.DAILY and len(self.resultados) != 1:
            raise ValueError("O relatório diário recebe exatamente um resultado.")
        if self.periodo == ReportPeriodSchema.WEEKLY and len(self.resultados) < 2:
            raise ValueError("O relatório semanal recebe de 2 a 7 resultados.")
        return self


class ImprovementSuggestionsRequestSchema(_MultiResultRequestBase):
    pass


class QuestionRequestSchema(_LLMRequestBase):
    resultado: OptimizeResponseSchema
    pergunta: str = Field(min_length=3, max_length=500)


class LLMValidationSchema(BaseModel):
    ids_citados: list[str]
    ids_desconhecidos: list[str]
    numeros_sem_correspondencia: list[str] = Field(
        description="Números decimais da resposta que não aparecem nos dados (alerta)."
    )
    tentativas: int


class ConsolidatedMetricsSchema(BaseModel):
    dias: int
    dias_executaveis: int
    distancia_total_km: float
    tempo_deslocamento_estimado_min: float
    total_entregas: int
    entregas_atendidas: int
    entregas_criticas: int
    carga_total_kg: float
    media_distancia_por_dia_km: float
    utilizacao_media_carga_pct: float
    total_restricoes_violadas: int
    dias_comparaveis_com_baseline: int
    distancia_baseline_dias_comparaveis_km: float
    economia_vs_baseline_km: float
    economia_vs_baseline_pct: float
    economia_tempo_estimado_min: float


class PeriodMetricsSchema(BaseModel):
    consolidado: ConsolidatedMetricsSchema
    dias: list[dict[str, Any]] = Field(
        description="Métricas por resultado: veículos, baseline e indicadores de melhoria."
    )


class LLMResponseSchema(BaseModel):
    conteudo: str = Field(description="Texto em Markdown (pt-BR) gerado pela LLM.")
    provedor: str
    modelo: str
    validacao: LLMValidationSchema
    metricas: PeriodMetricsSchema | None = Field(
        default=None,
        description="Números calculados em Python e enviados à LLM como contexto.",
    )
