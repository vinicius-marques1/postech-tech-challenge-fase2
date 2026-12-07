"""Pydantic request and response contracts for the route API."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator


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
    geracoes: int = Field(default=200, ge=1, le=200)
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
    veiculos: list[VehicleSchema] = Field(min_length=1, max_length=10)
    entregas: list[DeliverySchema] = Field(max_length=30)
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


class StopResponseSchema(BaseModel):
    ordem: int
    entrega_id: str
    destino: str
    lat: float
    lon: float
    prioridade: PrioritySchema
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
    paradas: list[StopResponseSchema]


class OptimizeResponseSchema(BaseModel):
    status: str
    executavel: bool
    resumo: dict[str, float | int | bool | list[ViolationSchema]]
    rotas: list[VehicleRouteResponseSchema]
    historico_distancia_km: list[float]
    geracoes_executadas: int
    tempo_execucao_ms: float
