"""Funções de distância, avaliação de fitness e ordenação de populações para o TSP."""

from __future__ import annotations

import math
from typing import Callable, Sequence, TypeVar

from route_optimizer.models import RoutePoint, extract_coordinates

T = TypeVar("T", bound=RoutePoint)
DistanceFn = Callable[[RoutePoint, RoutePoint], float]

EARTH_RADIUS_KM = 6371.0
_FITNESS_EPSILON = 1e-9


def calculate_euclidean_distance(point1: RoutePoint, point2: RoutePoint) -> float:
    """Calcula a distância euclidiana entre dois pontos ``(x, y)``."""
    x1, y1 = extract_coordinates(point1)
    x2, y2 = extract_coordinates(point2)
    return math.hypot(x1 - x2, y1 - y2)


def calculate_haversine_distance(point1: RoutePoint, point2: RoutePoint) -> float:
    """Calcula a distância geodésica em quilômetros entre dois pontos ``(lat, lon)``."""
    lat1, lon1 = extract_coordinates(point1)
    lat2, lon2 = extract_coordinates(point2)

    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return EARTH_RADIUS_KM * c


def get_distance_function(metric: str = "euclidean") -> DistanceFn:
    """Retorna a função de distância correspondente à métrica informada."""
    if metric == "euclidean":
        return calculate_euclidean_distance
    if metric == "haversine":
        return calculate_haversine_distance
    raise ValueError(f"Métrica de distância desconhecida: {metric!r}.")


def calculate_distance(
    point1: RoutePoint,
    point2: RoutePoint,
    metric: str = "euclidean",
) -> float:
    """Calcula a distância entre dois pontos usando a métrica escolhida."""
    return get_distance_function(metric)(point1, point2)


def calculate_route_distance(
    route: Sequence[RoutePoint],
    distance_fn: DistanceFn = calculate_euclidean_distance,
    closed_loop: bool = True,
) -> float:
    """Calcula a distância total percorrida em uma rota.

    Quando ``closed_loop=True`` (padrão do problema do caixeiro viajante),
    inclui o trecho de retorno do último ponto até o ponto inicial.
    """
    n = len(route)
    if n <= 1:
        return 0.0

    total = 0.0
    limit = n if closed_loop else n - 1
    for i in range(limit):
        total += distance_fn(route[i], route[(i + 1) % n])
    return total


def calculate_multi_route_distance(
    routes: Sequence[Sequence[RoutePoint]],
    distance_fn: DistanceFn = calculate_euclidean_distance,
    closed_loop: bool = True,
) -> float:
    """Soma a distância total de múltiplas sub-rotas (útil para cenários com vários veículos)."""
    return sum(
        calculate_route_distance(
            sub_route,
            distance_fn=distance_fn,
            closed_loop=closed_loop,
        )
        for sub_route in routes
    )


def calculate_fitness(
    route: Sequence[RoutePoint],
    distance_fn: DistanceFn = calculate_euclidean_distance,
    closed_loop: bool = True,
) -> float:
    """Calcula o score de fitness de uma rota (quanto maior, melhor).

    A função transforma o problema de minimização de distância em maximização
    de aptidão via ``1 / (distancia_total + epsilon)``, convenção compatível com
    seleção proporcional à aptidão (roleta) e torneio.
    """
    distance = calculate_route_distance(
        route,
        distance_fn=distance_fn,
        closed_loop=closed_loop,
    )
    return 1.0 / (distance + _FITNESS_EPSILON)


def sort_population(
    population: Sequence[list[T]],
    fitness_values: Sequence[float],
    *,
    higher_is_better: bool = True,
) -> tuple[list[list[T]], list[float]]:
    """Ordena a população de acordo com os valores de avaliação.

    Por padrão (``higher_is_better=True``), ordena do maior fitness para o menor.
    Para ordenar diretamente por distância (menor primeiro), informe
    ``higher_is_better=False``.
    """
    if len(population) != len(fitness_values):
        raise ValueError("population e fitness_values devem ter o mesmo tamanho.")
    if not population:
        return [], []

    combined = sorted(
        zip(population, fitness_values),
        key=lambda item: item[1],
        reverse=higher_is_better,
    )
    sorted_pop, sorted_fit = zip(*combined)
    return list(sorted_pop), list(sorted_fit)
