"""Genetic-algorithm solver for the medical vehicle-routing problem."""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from dataclasses import replace
from fractions import Fraction
from functools import lru_cache
from typing import Sequence

from route_optimizer.fitness import EARTH_RADIUS_KM
from route_optimizer.genetic_algorithm import GeneticAlgorithmTSP
from route_optimizer.geo import build_haversine_matrix
from route_optimizer.models import DeliveryPoint, GAConfig
from route_optimizer.vrp_models import (
    Delivery,
    DeliveryPriority,
    Depot,
    RouteStop,
    RouteViolation,
    Vehicle,
    VehicleRoute,
    VRPResult,
)

_PRIORITY_WEIGHTS = {
    DeliveryPriority.CRITICAL: 5.0,
    DeliveryPriority.REGULAR: 0.0,
}


@dataclass(frozen=True)
class _Partition:
    segments: tuple[tuple[int, int, int], ...]
    violation_score: float
    weighted_arrival_km: float
    distance_km: float
    vehicles_used: int


_PARTITION_CACHE_SIZE = 256


def optimize_vrp(
    depot: Depot,
    deliveries: Sequence[Delivery],
    vehicles: Sequence[Vehicle],
    config: GAConfig | None = None,
    *,
    road_distance_factor: float = 1.25,
) -> VRPResult:
    """Optimize delivery assignments and order for a fleet of vehicles.

    Capacity and autonomy are measured over closed routes that return to the
    depot. If no feasible assignment is found, the result contains a diagnostic
    candidate and explicit violations rather than claiming infeasibility.
    """
    deliveries = tuple(deliveries)
    vehicles = tuple(vehicles)
    _validate_scenario(depot, deliveries, vehicles)
    if not math.isfinite(road_distance_factor) or road_distance_factor < 1.0:
        raise ValueError("road_distance_factor deve ser finito e maior ou igual a 1.")

    if not deliveries:
        return VRPResult(
            feasible=True,
            routes=(),
            total_distance_km=0.0,
            served_deliveries=0,
            critical_deliveries=0,
            weighted_priority_distance_km=0.0,
            violations=(),
            best_distance_history=(0.0,),
            generations_run=0,
        )

    depot_point = DeliveryPoint(depot.id, depot.name, depot.latitude, depot.longitude)
    delivery_points = tuple(
        DeliveryPoint(item.id, item.destination, item.latitude, item.longitude)
        for item in deliveries
    )
    points = (depot_point, *delivery_points)
    matrix = build_haversine_matrix(
        tuple((point.x, point.y) for point in points),
        road_distance_factor=road_distance_factor,
    )
    delivery_by_id = {delivery.id: delivery for delivery in deliveries}
    point_index = {point.id: index for index, point in enumerate(points)}
    max_edge_km = math.pi * EARTH_RADIUS_KM * road_distance_factor
    max_total_distance = max_edge_km * (len(deliveries) + len(vehicles) + 1)
    max_weighted_arrival = (
        max_edge_km
        * (len(deliveries) + 1)
        * sum(_PRIORITY_WEIGHTS[item.priority] for item in deliveries)
    )
    feasible_objective_bound = max_total_distance + max_weighted_arrival
    violation_scale = feasible_objective_bound + 1.0
    infeasibility_penalty = feasible_objective_bound + 1.0

    @lru_cache(maxsize=_PARTITION_CACHE_SIZE)
    def partition(ordered_ids: tuple[str, ...]) -> _Partition:
        ordered_deliveries = tuple(delivery_by_id[item_id] for item_id in ordered_ids)
        return _best_partition(
            ordered_deliveries,
            vehicles,
            point_index,
            matrix,
            violation_scale=violation_scale,
        )

    def evaluate(route: Sequence[DeliveryPoint]) -> tuple[float, float]:
        order = tuple(point.id for point in route if point.id != depot.id)
        chosen = partition(order)
        objective = chosen.weighted_arrival_km + chosen.distance_km
        if chosen.violation_score > 0.0:
            objective += (
                infeasibility_penalty + chosen.violation_score * violation_scale
            )
        return chosen.distance_km, 1.0 / (objective + 1e-9)

    def decode(route: Sequence[DeliveryPoint]) -> list[list[DeliveryPoint]]:
        order = tuple(point.id for point in route if point.id != depot.id)
        chosen = partition(order)
        ordered = [point for point in route if point.id != depot.id]
        return [
            [depot_point, *ordered[start:end]]
            for _, start, end in chosen.segments
            if start < end
        ]

    base_config = config or GAConfig()
    ga_config = replace(base_config, distance_metric="haversine", fixed_start=True)
    solver = GeneticAlgorithmTSP(
        points,
        config=ga_config,
        route_evaluator=evaluate,
        route_decoder=decode,
        closed_loop=True,
    )
    ga_result = solver.run()
    final_order = tuple(
        point.id for point in ga_result.best_route if point.id != depot.id
    )
    final_partition = partition(final_order)
    route_results: list[VehicleRoute] = []
    all_violations: list[RouteViolation] = []
    ordered_deliveries = [
        delivery_by_id[point.id]
        for point in ga_result.best_route
        if point.id != depot.id
    ]

    for vehicle_index, start, end in final_partition.segments:
        if start == end:
            continue
        vehicle = vehicles[vehicle_index]
        assigned = ordered_deliveries[start:end]
        stops: list[RouteStop] = []
        current_distance = 0.0
        previous_point_index = 0
        for order, delivery in enumerate(assigned, start=1):
            next_index = point_index[delivery.id]
            leg_distance = matrix[previous_point_index][next_index]
            current_distance += leg_distance
            stops.append(
                RouteStop(
                    delivery=delivery,
                    order=order,
                    distance_from_previous_km=leg_distance,
                    cumulative_distance_km=current_distance,
                )
            )
            previous_point_index = next_index
        return_distance = matrix[previous_point_index][0]
        total_distance = current_distance + return_distance
        load = math.fsum(item.demand_kg for item in assigned)
        segment_violations = _segment_violations(
            vehicle,
            load,
            total_distance,
        )
        all_violations.extend(segment_violations)
        route_results.append(
            VehicleRoute(
                vehicle=vehicle,
                stops=tuple(stops),
                distance_km=total_distance,
                return_distance_km=return_distance,
                load_kg=load,
                violations=tuple(segment_violations),
            )
        )

    critical = [item for item in ordered_deliveries if item.priority == DeliveryPriority.CRITICAL]
    return VRPResult(
        feasible=not all_violations,
        routes=tuple(route_results),
        total_distance_km=sum(item.distance_km for item in route_results),
        served_deliveries=sum(len(item.stops) for item in route_results),
        critical_deliveries=len(critical),
        weighted_priority_distance_km=final_partition.weighted_arrival_km,
        violations=tuple(all_violations),
        best_distance_history=tuple(ga_result.best_distance_history),
        generations_run=ga_result.generations_run,
    )


def _validate_scenario(
    depot: Depot,
    deliveries: Sequence[Delivery],
    vehicles: Sequence[Vehicle],
) -> None:
    if not vehicles:
        raise ValueError("o cenário deve incluir ao menos um veículo.")
    total_demand_kg = sum(
        (Fraction(delivery.demand_kg) for delivery in deliveries),
        start=Fraction(),
    )
    if total_demand_kg > Fraction.from_float(sys.float_info.max):
        raise ValueError("a soma das demandas deve ser finita.")
    ids = [depot.id, *(item.id for item in deliveries)]
    if len(ids) != len(set(ids)):
        raise ValueError("IDs do depósito e das entregas devem ser únicos.")
    vehicle_ids = [vehicle.id for vehicle in vehicles]
    if len(vehicle_ids) != len(set(vehicle_ids)):
        raise ValueError("IDs dos veículos devem ser únicos.")


def _best_partition(
    deliveries: Sequence[Delivery],
    vehicles: Sequence[Vehicle],
    point_index: dict[str, int],
    matrix: list[list[float]],
    *,
    violation_scale: float,
) -> _Partition:
    vehicle_count = len(vehicles)
    delivery_count = len(deliveries)
    segment_metrics: list[list[tuple[float, float, float] | None]] = [
        [None] * (delivery_count + 1) for _ in range(delivery_count + 1)
    ]

    for start in range(delivery_count):
        path_distance = 0.0
        weighted_arrival = 0.0
        previous_index = 0
        for end in range(start + 1, delivery_count + 1):
            delivery = deliveries[end - 1]
            delivery_index = point_index[delivery.id]
            path_distance += matrix[previous_index][delivery_index]
            weighted_arrival += (
                _PRIORITY_WEIGHTS[delivery.priority] * path_distance
            )
            previous_index = delivery_index
            distance = path_distance + matrix[delivery_index][0]
            segment_metrics[start][end] = (
                distance,
                math.fsum(item.demand_kg for item in deliveries[start:end]),
                weighted_arrival,
            )

    def find_partition(*, allow_violations: bool) -> _Partition | None:
        states: dict[int, _Partition] = {
            0: _Partition((), 0.0, 0.0, 0.0, 0)
        }
        for vehicle_index, vehicle in enumerate(vehicles):
            next_states: dict[int, _Partition] = {}
            for start, prior in states.items():
                for end in range(start, delivery_count + 1):
                    if start == end:
                        segment_distance = segment_weighted_arrival = 0.0
                        segment_violation = 0.0
                    else:
                        metrics = segment_metrics[start][end]
                        assert metrics is not None
                        segment_distance, load, segment_weighted_arrival = metrics
                        segment_violation = _segment_violation_score(
                            vehicle,
                            load,
                            segment_distance,
                        )
                        if segment_violation and not allow_violations:
                            continue

                    candidate = _Partition(
                        segments=(
                            prior.segments
                            + (
                                ((vehicle_index, start, end),)
                                if start != end
                                else ()
                            )
                        ),
                        violation_score=prior.violation_score + segment_violation,
                        weighted_arrival_km=(
                            prior.weighted_arrival_km + segment_weighted_arrival
                        ),
                        distance_km=prior.distance_km + segment_distance,
                        vehicles_used=prior.vehicles_used + int(start != end),
                    )
                    current = next_states.get(end)
                    candidate_key = _partition_key(
                        candidate,
                        violation_scale=violation_scale,
                    )
                    if current is None or candidate_key < _partition_key(
                        current,
                        violation_scale=violation_scale,
                    ):
                        next_states[end] = candidate
            states = next_states
            if not states:
                return None
        return states.get(delivery_count)

    feasible = find_partition(allow_violations=False)
    if feasible is not None:
        return feasible

    diagnostic = find_partition(allow_violations=True)
    assert diagnostic is not None
    return diagnostic


def _partition_key(
    partition: _Partition,
    *,
    violation_scale: float,
) -> tuple[float, int]:
    primary_objective = (
        partition.violation_score * violation_scale
        + partition.weighted_arrival_km
        + partition.distance_km
    )
    return primary_objective, partition.vehicles_used


def _segment_violation_score(
    vehicle: Vehicle,
    load_kg: float,
    distance_km: float,
) -> float:
    capacity_excess = load_kg - vehicle.capacity_max_kg
    autonomy_excess = distance_km - vehicle.autonomy_max_km
    score = 0.0
    if capacity_excess > 1e-9:
        score += capacity_excess / vehicle.capacity_max_kg
    if autonomy_excess > 1e-9:
        score += autonomy_excess / vehicle.autonomy_max_km
    return score


def _segment_violations(
    vehicle: Vehicle,
    load_kg: float,
    distance_km: float,
) -> list[RouteViolation]:
    violations = []
    if load_kg > vehicle.capacity_max_kg + 1e-9:
        violations.append(
            RouteViolation(
                "capacity_exceeded",
                vehicle.id,
                load_kg - vehicle.capacity_max_kg,
                "kg",
            )
        )
    if distance_km > vehicle.autonomy_max_km + 1e-9:
        violations.append(
            RouteViolation(
                "autonomy_exceeded",
                vehicle.id,
                distance_km - vehicle.autonomy_max_km,
                "km",
            )
        )
    return violations
