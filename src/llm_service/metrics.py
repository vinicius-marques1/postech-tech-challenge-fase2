"""Deterministic aggregations computed before any prompt is built.

The LLM never calculates routes or metrics: every number it may cite comes
from the genetic-algorithm result or from the functions in this module. The
input is the JSON contract returned by ``POST /api/v1/routes/optimize``
(``OptimizeResponseSchema.model_dump()``), so this package does not depend on
the HTTP layer.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

from route_optimizer.fitness import calculate_haversine_distance
from route_optimizer.genetic_algorithm import nearest_neighbor_route
from route_optimizer.models import DeliveryPoint

DEFAULT_AVERAGE_SPEED_KMH = 30.0
IDLE_THRESHOLD_PCT = 50.0
CRITICAL = "critica"

Result = Mapping[str, Any]


def _r(value: float, digits: int = 2) -> float:
    return round(float(value), digits)


def _pct(part: float, whole: float) -> float:
    return _r(100.0 * part / whole, 1) if whole > 0 else 0.0


def _minutes(distance_km: float, speed_kmh: float) -> float:
    return _r(distance_km / speed_kmh * 60.0, 1)


def vehicle_facts(route: Mapping[str, Any], speed_kmh: float) -> dict[str, Any]:
    """Per-vehicle facts: ordered stops, load, autonomy usage and priority order."""
    stops = list(route["paradas"])
    distance = float(route["distancia_km"])
    load = float(route["carga_total_kg"])
    capacity = float(route["capacidade_max_kg"])
    autonomy = float(route["autonomia_max_km"])
    critical_orders = [s["ordem"] for s in stops if s["prioridade"] == CRITICAL]
    regular_orders = [s["ordem"] for s in stops if s["prioridade"] != CRITICAL]
    # A "priority inversion" is a regular stop served before a critical one.
    inversions = sum(
        1 for c in critical_orders for r in regular_orders if r < c
    )
    return {
        "veiculo_id": route["veiculo_id"],
        "veiculo_nome": route["veiculo_nome"],
        "paradas": [
            {
                "ordem": s["ordem"],
                "entrega_id": s["entrega_id"],
                "destino": s["destino"],
                "prioridade": s["prioridade"],
                "demanda_kg": _r(s.get("demanda_kg", 0.0)),
                "descricao_carga": s.get("descricao_carga") or "não informada",
                "distancia_trecho_km": _r(s["distancia_trecho_km"]),
                "distancia_acumulada_km": _r(s["distancia_acumulada_km"]),
            }
            for s in stops
        ],
        "total_paradas": len(stops),
        "entregas_criticas": len(critical_orders),
        "ordens_das_criticas": critical_orders,
        "inversoes_de_prioridade": inversions,
        "distancia_retorno_km": _r(route["distancia_retorno_km"]),
        "distancia_total_km": _r(distance),
        "tempo_deslocamento_estimado_min": _minutes(distance, speed_kmh),
        "carga_total_kg": _r(load),
        "capacidade_max_kg": _r(capacity),
        "utilizacao_carga_pct": _pct(load, capacity),
        "carga_ociosa_kg": _r(max(capacity - load, 0.0)),
        "autonomia_max_km": _r(autonomy),
        "utilizacao_autonomia_pct": _pct(distance, autonomy),
        "autonomia_restante_km": _r(max(autonomy - distance, 0.0)),
        "violacoes": [dict(v) for v in route.get("violacoes", [])],
    }


def nearest_neighbor_baseline(result: Result) -> dict[str, Any]:
    """Greedy nearest-neighbor plan over the same depot, deliveries and fleet.

    Reuses ``route_optimizer.nearest_neighbor_route`` to order all deliveries
    from the depot with the same Haversine x road-factor distance, then fills
    the vehicles used by the GA in order, opening the next vehicle whenever
    capacity or autonomy (including the return) would be exceeded. Vehicles
    left unused by the GA are not part of the response and are not considered.
    """
    depot = result["deposito"]
    factor = float(result.get("fator_distancia_viaria") or 1.25)
    stops = [s for route in result["rotas"] for s in route["paradas"]]
    if not stops:
        return {"factivel": True, "distancia_total_km": 0.0, "veiculos_utilizados": 0,
                "entregas_nao_alocadas": []}

    def dist(a: DeliveryPoint, b: DeliveryPoint) -> float:
        return calculate_haversine_distance(a, b) * factor

    depot_point = DeliveryPoint(depot["id"], depot["nome"], depot["lat"], depot["lon"])
    points = [depot_point] + [
        DeliveryPoint(s["entrega_id"], s["destino"], s["lat"], s["lon"]) for s in stops
    ]
    demand = {s["entrega_id"]: float(s.get("demanda_kg", 0.0)) for s in stops}
    order = nearest_neighbor_route(points, distance_fn=dist, start_index=0)[1:]

    vehicles = list(result["rotas"])
    vehicle_index = 0
    current, load, travelled = depot_point, 0.0, 0.0
    total = 0.0
    used = 0
    unassigned: list[str] = []

    def close_vehicle() -> None:
        nonlocal total, current, load, travelled, used
        if current is not depot_point:
            total += travelled + dist(current, depot_point)
            used += 1
        current, load, travelled = depot_point, 0.0, 0.0

    def fits_empty(vehicle: Result, point: DeliveryPoint) -> bool:
        return demand[point.id] <= float(vehicle["capacidade_max_kg"]) and 2 * dist(
            depot_point, point
        ) <= float(vehicle["autonomia_max_km"])

    for point in order:
        placed = False
        while vehicle_index < len(vehicles):
            vehicle = vehicles[vehicle_index]
            leg = dist(current, point)
            fits_load = load + demand[point.id] <= float(vehicle["capacidade_max_kg"])
            fits_range = travelled + leg + dist(point, depot_point) <= float(
                vehicle["autonomia_max_km"]
            )
            if fits_load and fits_range:
                load += demand[point.id]
                travelled += leg
                current = point
                placed = True
                break
            if current is depot_point:
                # Does not fit this empty vehicle: move on to the next vehicle
                # that could carry it on its own, or leave it unassigned.
                if not any(
                    fits_empty(v, point) for v in vehicles[vehicle_index + 1 :]
                ):
                    break
            else:
                close_vehicle()
            vehicle_index += 1
        if not placed:
            unassigned.append(point.id)
    close_vehicle()
    return {
        "factivel": not unassigned,
        "distancia_total_km": _r(total),
        "veiculos_utilizados": used,
        "entregas_nao_alocadas": unassigned,
    }


def plan_metrics(
    result: Result, *, average_speed_kmh: float = DEFAULT_AVERAGE_SPEED_KMH
) -> dict[str, Any]:
    """Aggregate one optimization result for reports and suggestions."""
    summary = result["resumo"]
    vehicles = [vehicle_facts(route, average_speed_kmh) for route in result["rotas"]]
    total_km = float(summary["distancia_total_km"])
    total_load = sum(v["carga_total_kg"] for v in vehicles)
    total_capacity = sum(v["capacidade_max_kg"] for v in vehicles)
    distances = [v["distancia_total_km"] for v in vehicles]

    baseline = nearest_neighbor_baseline(result)
    comparison: dict[str, Any] = {
        "metodo": "vizinho mais próximo + preenchimento guloso da mesma frota",
        "distancia_baseline_km": baseline["distancia_total_km"],
        "baseline_factivel": baseline["factivel"],
        "entregas_nao_alocadas_baseline": baseline["entregas_nao_alocadas"],
        "comparavel": bool(result["executavel"] and baseline["factivel"]),
    }
    if comparison["comparavel"]:
        saving = baseline["distancia_total_km"] - total_km
        comparison.update(
            economia_km=_r(saving),
            economia_pct=_pct(saving, baseline["distancia_total_km"]),
            economia_tempo_estimado_min=_minutes(saving, average_speed_kmh),
        )

    critical_stops = [
        (v["veiculo_id"], p) for v in vehicles for p in v["paradas"]
        if p["prioridade"] == CRITICAL
    ]
    return {
        "status": result["status"],
        "executavel": bool(result["executavel"]),
        "deposito": {"id": result["deposito"]["id"], "nome": result["deposito"]["nome"]},
        "velocidade_media_considerada_kmh": _r(average_speed_kmh, 1),
        "distancia_total_km": _r(total_km),
        "tempo_deslocamento_estimado_min": _minutes(total_km, average_speed_kmh),
        "veiculos_utilizados": len(vehicles),
        "total_entregas": int(summary["total_entregas"]),
        "entregas_atendidas": int(summary["entregas_atendidas"]),
        "entregas_criticas": int(summary["entregas_criticas"]),
        "distancia_media_por_veiculo_km": _r(total_km / len(vehicles)) if vehicles else 0.0,
        "distancia_media_por_entrega_km": (
            _r(total_km / summary["entregas_atendidas"])
            if summary["entregas_atendidas"] else 0.0
        ),
        "carga_total_kg": _r(total_load),
        "utilizacao_media_carga_pct": _pct(total_load, total_capacity),
        "maior_rota_km": max(distances, default=0.0),
        "menor_rota_km": min(distances, default=0.0),
        "distancia_maxima_ate_entrega_critica_km": max(
            (p["distancia_acumulada_km"] for _, p in critical_stops), default=0.0
        ),
        "comparativo_baseline": comparison,
        "indicadores_melhoria": {
            "restricoes_violadas": [dict(v) for v in summary["restricoes_violadas"]],
            "veiculos_com_carga_ociosa": [
                v["veiculo_id"] for v in vehicles
                if 100.0 - v["utilizacao_carga_pct"] > IDLE_THRESHOLD_PCT
            ],
            "veiculos_com_autonomia_ociosa": [
                v["veiculo_id"] for v in vehicles
                if 100.0 - v["utilizacao_autonomia_pct"] > IDLE_THRESHOLD_PCT
            ],
            "veiculos_com_uma_parada": [
                v["veiculo_id"] for v in vehicles if v["total_paradas"] == 1
            ],
            "inversoes_de_prioridade": {
                v["veiculo_id"]: v["inversoes_de_prioridade"]
                for v in vehicles if v["inversoes_de_prioridade"]
            },
            "limite_ociosidade_pct": IDLE_THRESHOLD_PCT,
        },
        "veiculos": [
            {k: v for k, v in item.items() if k != "paradas"} for item in vehicles
        ],
    }


def period_metrics(
    results: Sequence[Result],
    *,
    labels: Sequence[str] | None = None,
    average_speed_kmh: float = DEFAULT_AVERAGE_SPEED_KMH,
) -> dict[str, Any]:
    """Aggregate one (daily) or several (weekly) optimization results."""
    if not results:
        raise ValueError("Informe ao menos um resultado de otimização.")
    if labels is not None and len(labels) != len(results):
        raise ValueError("rotulos deve ter o mesmo tamanho de resultados.")
    days = [plan_metrics(r, average_speed_kmh=average_speed_kmh) for r in results]
    for index, day in enumerate(days):
        day["rotulo"] = labels[index] if labels else f"Dia {index + 1}"
    total_km = sum(d["distancia_total_km"] for d in days)
    comparable = [d for d in days if d["comparativo_baseline"]["comparavel"]]
    baseline_km = sum(d["comparativo_baseline"]["distancia_baseline_km"] for d in comparable)
    ga_comparable_km = sum(d["distancia_total_km"] for d in comparable)
    saving = baseline_km - ga_comparable_km
    consolidated = {
        "dias": len(days),
        "dias_executaveis": sum(1 for d in days if d["executavel"]),
        "distancia_total_km": _r(total_km),
        "tempo_deslocamento_estimado_min": _minutes(total_km, average_speed_kmh),
        "total_entregas": sum(d["total_entregas"] for d in days),
        "entregas_atendidas": sum(d["entregas_atendidas"] for d in days),
        "entregas_criticas": sum(d["entregas_criticas"] for d in days),
        "carga_total_kg": _r(sum(d["carga_total_kg"] for d in days)),
        "media_distancia_por_dia_km": _r(total_km / len(days)),
        "utilizacao_media_carga_pct": _r(
            sum(d["utilizacao_media_carga_pct"] for d in days) / len(days), 1
        ),
        "total_restricoes_violadas": sum(
            len(d["indicadores_melhoria"]["restricoes_violadas"]) for d in days
        ),
        "dias_comparaveis_com_baseline": len(comparable),
        "distancia_baseline_dias_comparaveis_km": _r(baseline_km),
        "economia_vs_baseline_km": _r(saving),
        "economia_vs_baseline_pct": _pct(saving, baseline_km),
        "economia_tempo_estimado_min": _minutes(saving, average_speed_kmh),
    }
    return {"consolidado": consolidated, "dias": days}


def known_ids(results: Sequence[Result]) -> dict[str, set[str]]:
    """IDs the model is allowed to cite (vehicles, deliveries and depots)."""
    vehicles: set[str] = set()
    deliveries: set[str] = set()
    depots: set[str] = set()
    for result in results:
        depots.add(result["deposito"]["id"])
        for route in result["rotas"]:
            vehicles.add(route["veiculo_id"])
            deliveries.update(s["entrega_id"] for s in route["paradas"])
    return {"veiculos": vehicles, "entregas": deliveries, "depositos": depots}


def is_finite_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
