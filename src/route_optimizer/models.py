"""Modelos de dados e configurações do otimizador de rotas via Algoritmo Genético."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

Coordinate = tuple[float, float]


@dataclass(frozen=True)
class DeliveryPoint:
    """Representa um ponto de entrega no contexto de rotas médicas.

    Pode ser usado diretamente no algoritmo genético no lugar de tuplas simples
    ``(x, y)``. Para distâncias euclidianas, ``x`` e ``y`` representam coordenadas
    cartesianas. Para distância de Haversine (``distance_metric="haversine"``),
    ``x`` representa a latitude e ``y`` representa a longitude, em graus decimais.
    """

    id: str
    name: str
    x: float
    y: float

    @property
    def coords(self) -> Coordinate:
        """Retorna o par de coordenadas ``(x, y)`` do ponto."""
        return (self.x, self.y)


RoutePoint = Coordinate | DeliveryPoint
Route = list[Any]

VALID_SELECTION_METHODS = ("tournament", "roulette", "top_k")
VALID_CROSSOVER_METHODS = ("ox", "pmx")
VALID_MUTATION_METHODS = ("inversion", "swap", "adjacent_swap")
VALID_DISTANCE_METRICS = ("euclidean", "haversine")
VALID_VISUALIZATION_MODES = ("none", "live", "final")


def extract_coordinates(point: RoutePoint) -> Coordinate:
    """Extrai ``(x, y)`` de uma tupla de coordenadas ou de um ``DeliveryPoint``."""
    if isinstance(point, DeliveryPoint):
        return point.coords
    return (float(point[0]), float(point[1]))


@dataclass(frozen=True)
class GAConfig:
    """Hiperparâmetros e opções do Algoritmo Genético para o problema do caixeiro viajante."""

    population_size: int = 100
    generations: int = 300
    crossover_rate: float = 0.9
    mutation_rate: float = 0.2
    elitism_size: int = 2
    selection_method: str = "tournament"
    tournament_size: int = 5
    top_k: int = 10
    crossover_method: str = "ox"
    mutation_method: str = "inversion"
    mutation_intensity: int = 1
    distance_metric: str = "euclidean"
    fixed_start: bool = False
    stagnation_limit: int | None = None
    visualization: str = "none"
    visualization_fps: int = 20
    seed: int | None = None

    def __post_init__(self) -> None:
        if self.population_size < 2:
            raise ValueError("population_size deve ser maior ou igual a 2.")
        if self.generations < 1:
            raise ValueError("generations deve ser maior ou igual a 1.")
        if not 0.0 <= self.crossover_rate <= 1.0:
            raise ValueError("crossover_rate deve estar entre 0.0 e 1.0.")
        if not 0.0 <= self.mutation_rate <= 1.0:
            raise ValueError("mutation_rate deve estar entre 0.0 e 1.0.")
        if not 0 <= self.elitism_size < self.population_size:
            raise ValueError("elitism_size deve estar entre 0 e population_size - 1.")
        if self.selection_method not in VALID_SELECTION_METHODS:
            raise ValueError(
                f"selection_method inválido: {self.selection_method!r}. "
                f"Opções válidas: {VALID_SELECTION_METHODS}."
            )
        if self.tournament_size < 2:
            raise ValueError("tournament_size deve ser maior ou igual a 2.")
        if self.top_k < 1:
            raise ValueError("top_k deve ser maior ou igual a 1.")
        if self.crossover_method not in VALID_CROSSOVER_METHODS:
            raise ValueError(
                f"crossover_method inválido: {self.crossover_method!r}. "
                f"Opções válidas: {VALID_CROSSOVER_METHODS}."
            )
        if self.mutation_method not in VALID_MUTATION_METHODS:
            raise ValueError(
                f"mutation_method inválido: {self.mutation_method!r}. "
                f"Opções válidas: {VALID_MUTATION_METHODS}."
            )
        if self.mutation_intensity < 1:
            raise ValueError("mutation_intensity deve ser maior ou igual a 1.")
        if self.distance_metric not in VALID_DISTANCE_METRICS:
            raise ValueError(
                f"distance_metric inválido: {self.distance_metric!r}. "
                f"Opções válidas: {VALID_DISTANCE_METRICS}."
            )
        if self.stagnation_limit is not None and self.stagnation_limit < 1:
            raise ValueError("stagnation_limit deve ser maior ou igual a 1 ou None.")
        if self.visualization not in VALID_VISUALIZATION_MODES:
            raise ValueError(
                f"visualization inválido: {self.visualization!r}. "
                f"Opções válidas: {VALID_VISUALIZATION_MODES}."
            )
        if self.visualization_fps < 1:
            raise ValueError("visualization_fps deve ser maior ou igual a 1.")


@dataclass
class GenerationSnapshot:
    """Estado de uma geração durante a execução passo a passo do Algoritmo Genético."""

    generation: int
    best_route: Route
    candidate_route: Route
    best_distance: float
    avg_distance: float
    best_fitness: float
    initial_best_distance: float
    improvement_pct: float
    best_distance_history: list[float] = field(default_factory=list)
    avg_distance_history: list[float] = field(default_factory=list)
    finished: bool = False


@dataclass
class GAResult:
    """Resultado consolidado de uma execução do Algoritmo Genético."""

    best_route: Route
    best_distance: float
    best_fitness: float
    initial_best_distance: float
    improvement_pct: float
    generations_run: int
    best_distance_history: list[float] = field(default_factory=list)
    avg_distance_history: list[float] = field(default_factory=list)
