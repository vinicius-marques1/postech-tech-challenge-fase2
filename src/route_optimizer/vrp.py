"""Genetic-algorithm solver for the medical vehicle-routing problem."""

from __future__ import annotations

import math
from dataclasses import dataclass
from dataclasses import replace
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
    DeliveryPriority.REGULAR: 1.0,
}


@dataclass(frozen=True)
class _Segment:
    distance_km: float
    load_kg: float
    weighted_arrival_km: float
    violation_score: float
    violations: tuple[RouteViolation, ...]


@dataclass(frozen=True)
class _Partition:
    segments: tuple[tuple[int, int, int], ...]
    violation_score: float
    weighted_arrival_km: float
    distance_km: float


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
    violation_scale = max_total_distance + max_weighted_arrival + 1.0

    def partition(route: Sequence[DeliveryPoint]) -> _Partition:
        ordered_ids = [point.id for point in route if point.id != depot.id]
        ordered_deliveries = [delivery_by_id[item_id] for item_id in ordered_ids]
        return _best_partition(
            ordered_deliveries,
            vehicles,
            point_index,
            matrix,
        )

    def evaluate(route: Sequence[DeliveryPoint]) -> tuple[float, float]:
        chosen = partition(route)
        objective = (
            chosen.violation_score * violation_scale
            + chosen.weighted_arrival_km
            + chosen.distance_km
        )
        return chosen.distance_km, 1.0 / (objective + 1e-9)

    def decode(route: Sequence[DeliveryPoint]) -> list[list[DeliveryPoint]]:
        chosen = partition(route)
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
    final_partition = partition(ga_result.best_route)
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
        load = sum(item.demand_kg for item in assigned)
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
) -> _Partition:
    vehicle_count = len(vehicles)
    delivery_count = len(deliveries)
    segment_cache: dict[tuple[int, int, int], _Segment] = {}

    for vehicle_index, vehicle in enumerate(vehicles):
        for start in range(delivery_count + 1):
            load = 0.0
            path_distance = 0.0
            weighted_arrival = 0.0
            previous_index = 0
            for end in range(start + 1, delivery_count + 1):
                delivery = deliveries[end - 1]
                delivery_index = point_index[delivery.id]
                leg = matrix[previous_index][delivery_index]
                path_distance += leg
                load += delivery.demand_kg
                weighted_arrival += (
                    _PRIORITY_WEIGHTS[delivery.priority] * path_distance
                )
                previous_index = delivery_index
                distance = path_distance + matrix[delivery_index][0]
                violations = _segment_violations(vehicle, load, distance)
                violation_score = sum(
                    violation.excess
                    / (
                        vehicle.capacity_max_kg
                        if violation.unit == "kg"
                        else vehicle.autonomy_max_km
                    )
                    for violation in violations
                )
                segment_cache[(vehicle_index, start, end)] = _Segment(
                    distance,
                    load,
                    weighted_arrival,
                    violation_score,
                    tuple(violations),
                )

    empty = _Partition((), 0.0, 0.0, 0.0)
    states: list[dict[int, _Partition]] = [{0: empty}]
    for vehicle_index in range(vehicle_count):
        next_states: dict[int, _Partition] = {}
        for start, prior in states[-1].items():
            for end in range(start, delivery_count + 1):
                segment = (
                    segment_cache.get((vehicle_index, start, end))
                    if start != end
                    else None
                )
                candidate = _Partition(
                    segments=(
                        prior.segments
                        + (((vehicle_index, start, end),) if start != end else ())
                    ),
                    violation_score=prior.violation_score
                    + (segment.violation_score if segment else 0.0),
                    weighted_arrival_km=prior.weighted_arrival_km
                    + (segment.weighted_arrival_km if segment else 0.0),
                    distance_km=prior.distance_km
                    + (segment.distance_km if segment else 0.0),
                )
                current = next_states.get(end)
                if current is None or _partition_key(candidate) < _partition_key(current):
                    next_states[end] = candidate
        states.append(next_states)
    return states[-1][delivery_count]


def _partition_key(partition: _Partition) -> tuple[float, float, float]:
    return (
        partition.violation_score,
        partition.weighted_arrival_km,
        partition.distance_km,
    )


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
