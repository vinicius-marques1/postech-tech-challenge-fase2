"""Domain models for the medical vehicle-routing problem."""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum

from route_optimizer.geo import validate_coordinate


class DeliveryPriority(StrEnum):
    CRITICAL = "critica"
    REGULAR = "regular"


@dataclass(frozen=True)
class Depot:
    id: str
    name: str
    latitude: float
    longitude: float

    def __post_init__(self) -> None:
        if not self.id.strip() or not self.name.strip():
            raise ValueError("depósito deve ter id e nome não vazios.")
        validate_coordinate((self.latitude, self.longitude))


@dataclass(frozen=True)
class Delivery:
    id: str
    destination: str
    latitude: float
    longitude: float
    demand_kg: float
    priority: DeliveryPriority = DeliveryPriority.REGULAR
    cargo_description: str | None = None

    def __post_init__(self) -> None:
        if not self.id.strip() or not self.destination.strip():
            raise ValueError("entrega deve ter id e destino não vazios.")
        validate_coordinate((self.latitude, self.longitude))
        if not math.isfinite(self.demand_kg) or self.demand_kg <= 0.0:
            raise ValueError("demand_kg deve ser finito e maior que zero.")
        try:
            priority = DeliveryPriority(self.priority)
        except ValueError as exc:
            raise ValueError(f"prioridade inválida: {self.priority!r}.") from exc
        object.__setattr__(self, "priority", priority)


@dataclass(frozen=True)
class Vehicle:
    id: str
    name: str
    capacity_max_kg: float
    autonomy_max_km: float

    def __post_init__(self) -> None:
        if not self.id.strip() or not self.name.strip():
            raise ValueError("veículo deve ter id e nome não vazios.")
        if not math.isfinite(self.capacity_max_kg) or self.capacity_max_kg <= 0.0:
            raise ValueError("capacity_max_kg deve ser finito e maior que zero.")
        if not math.isfinite(self.autonomy_max_km) or self.autonomy_max_km <= 0.0:
            raise ValueError("autonomy_max_km deve ser finito e maior que zero.")


@dataclass(frozen=True)
class RouteViolation:
    code: str
    vehicle_id: str
    excess: float
    unit: str


@dataclass(frozen=True)
class RouteStop:
    delivery: Delivery
    order: int
    distance_from_previous_km: float
    cumulative_distance_km: float


@dataclass(frozen=True)
class VehicleRoute:
    vehicle: Vehicle
    stops: tuple[RouteStop, ...]
    distance_km: float
    return_distance_km: float
    load_kg: float
    violations: tuple[RouteViolation, ...]


@dataclass(frozen=True)
class VRPResult:
    feasible: bool
    routes: tuple[VehicleRoute, ...]
    total_distance_km: float
    served_deliveries: int
    critical_deliveries: int
    weighted_priority_distance_km: float
    violations: tuple[RouteViolation, ...]
    best_distance_history: tuple[float, ...]
    generations_run: int
