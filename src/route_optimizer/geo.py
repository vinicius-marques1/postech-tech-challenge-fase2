"""Geographic distance helpers for route optimization."""

from __future__ import annotations

import math
from collections.abc import Sequence

from route_optimizer.fitness import calculate_haversine_distance
from route_optimizer.models import Coordinate


def validate_coordinate(coordinate: Coordinate) -> None:
    latitude, longitude = coordinate
    if not math.isfinite(latitude) or not -90.0 <= latitude <= 90.0:
        raise ValueError("latitude deve estar entre -90 e 90 graus.")
    if not math.isfinite(longitude) or not -180.0 <= longitude <= 180.0:
        raise ValueError("longitude deve estar entre -180 e 180 graus.")


def build_haversine_matrix(
    coordinates: Sequence[Coordinate],
    *,
    road_distance_factor: float = 1.25,
) -> list[list[float]]:
    """Build a symmetric distance matrix in estimated road kilometers."""
    if not math.isfinite(road_distance_factor) or road_distance_factor < 1.0:
        raise ValueError("road_distance_factor deve ser finito e maior ou igual a 1.")

    for coordinate in coordinates:
        validate_coordinate(coordinate)

    size = len(coordinates)
    matrix = [[0.0] * size for _ in range(size)]
    for i in range(size):
        for j in range(i + 1, size):
            distance = (
                calculate_haversine_distance(coordinates[i], coordinates[j])
                * road_distance_factor
            )
            matrix[i][j] = distance
            matrix[j][i] = distance
    return matrix
