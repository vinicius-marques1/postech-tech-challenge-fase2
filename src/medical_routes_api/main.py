"""FastAPI application for route optimization."""

from __future__ import annotations

import os
from time import perf_counter

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from llm_service import settings_from_env
from llm_service.config import load_dotenv_if_available
from route_optimizer.models import GAConfig
from route_optimizer.vrp import optimize_vrp
from route_optimizer.vrp_models import (
    Delivery,
    DeliveryPriority,
    Depot,
    Vehicle,
)

from .llm_routes import router as llm_router
from .schemas import (
    DepotResponseSchema,
    HealthResponseSchema,
    OptimizeRequestSchema,
    OptimizeResponseSchema,
    PrioritySchema,
    StopResponseSchema,
    SummarySchema,
    VehicleRouteResponseSchema,
    ViolationSchema,
)

app = FastAPI(
    title="Medical Route Optimizer",
    description="Genetic-algorithm optimization for medical delivery routes.",
    version="1.0.0",
)

DEFAULT_CORS_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173"


def cors_origins_from_env() -> list[str]:
    """Return allowed CORS origins from ``CORS_ALLOW_ORIGINS`` (comma-separated).

    ``.env`` is loaded first so the value can live there, like the LLM settings.
    """
    load_dotenv_if_available()
    raw = os.getenv("CORS_ALLOW_ORIGINS", DEFAULT_CORS_ORIGINS)
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins_from_env(),
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)
app.include_router(llm_router)


@app.get("/health", response_model=HealthResponseSchema, tags=["health"])
def health() -> HealthResponseSchema:
    settings = settings_from_env()
    return HealthResponseSchema(
        status="ok",
        llm_configurado=settings.configured,
        llm_provedor=settings.provider,
        llm_modelo=settings.model,
    )


@app.post(
    "/api/v1/routes/optimize",
    response_model=OptimizeResponseSchema,
    tags=["routes"],
)
def optimize_routes(request: OptimizeRequestSchema) -> OptimizeResponseSchema:
    started_at = perf_counter()
    params = request.parametros_ag
    config = GAConfig(
        population_size=params.tamanho_populacao,
        generations=params.geracoes,
        mutation_rate=params.taxa_mutacao,
        crossover_rate=params.taxa_crossover,
        elitism_size=params.elitismo,
        distance_metric="haversine",
        fixed_start=True,
        visualization="none",
        seed=params.seed,
    )
    try:
        result = optimize_vrp(
            Depot(
                request.deposito.id,
                request.deposito.nome,
                request.deposito.lat,
                request.deposito.lon,
            ),
            [
                Delivery(
                    item.id,
                    item.destino,
                    item.lat,
                    item.lon,
                    item.demanda_kg,
                    DeliveryPriority(item.prioridade.value),
                    item.descricao_carga,
                )
                for item in request.entregas
            ],
            [
                Vehicle(
                    item.id,
                    item.nome,
                    item.capacidade_max_kg,
                    item.autonomia_max_km,
                )
                for item in request.veiculos
            ],
            config,
            road_distance_factor=request.fator_distancia_viaria,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    routes = [
        VehicleRouteResponseSchema(
            veiculo_id=route.vehicle.id,
            veiculo_nome=route.vehicle.name,
            distancia_km=route.distance_km,
            distancia_retorno_km=route.return_distance_km,
            autonomia_max_km=route.vehicle.autonomy_max_km,
            carga_total_kg=route.load_kg,
            capacidade_max_kg=route.vehicle.capacity_max_kg,
            violacoes=[
                ViolationSchema(
                    code=item.code,
                    veiculo_id=item.vehicle_id,
                    excesso=item.excess,
                    unidade=item.unit,
                )
                for item in route.violations
            ],
            paradas=[
                StopResponseSchema(
                    ordem=stop.order,
                    entrega_id=stop.delivery.id,
                    destino=stop.delivery.destination,
                    lat=stop.delivery.latitude,
                    lon=stop.delivery.longitude,
                    prioridade=PrioritySchema(stop.delivery.priority.value),
                    demanda_kg=stop.delivery.demand_kg,
                    descricao_carga=stop.delivery.cargo_description,
                    distancia_trecho_km=stop.distance_from_previous_km,
                    distancia_acumulada_km=stop.cumulative_distance_km,
                )
                for stop in route.stops
            ],
        )
        for route in result.routes
    ]
    violations = [
        ViolationSchema(
            code=item.code,
            veiculo_id=item.vehicle_id,
            excesso=item.excess,
            unidade=item.unit,
        )
        for item in result.violations
    ]
    return OptimizeResponseSchema(
        status="feasible" if result.feasible else "no_feasible_solution_found",
        executavel=result.feasible,
        deposito=DepotResponseSchema(
            id=request.deposito.id,
            nome=request.deposito.nome,
            lat=request.deposito.lat,
            lon=request.deposito.lon,
        ),
        fator_distancia_viaria=request.fator_distancia_viaria,
        resumo=SummarySchema(
            distancia_total_km=result.total_distance_km,
            veiculos_utilizados=len(routes),
            total_entregas=len(request.entregas),
            entregas_atendidas=result.served_deliveries,
            entregas_criticas=result.critical_deliveries,
            distancia_ponderada_prioridade_km=result.weighted_priority_distance_km,
            restricoes_violadas=violations,
        ),
        rotas=routes,
        historico_distancia_km=list(result.best_distance_history),
        geracoes_executadas=result.generations_run,
        tempo_execucao_ms=(perf_counter() - started_at) * 1000.0,
    )
