"""Motor principal do Algoritmo Genético para o Problema do Caixeiro Viajante (TSP)."""

from __future__ import annotations

import random
from typing import Callable, Generic, Iterator, Sequence, TypeVar

from route_optimizer.fitness import (
    DistanceFn,
    calculate_euclidean_distance,
    calculate_route_distance,
    get_distance_function,
)
from route_optimizer.models import GAConfig, GAResult, GenerationSnapshot, RoutePoint
from route_optimizer.operators import (
    crossover,
    generate_random_population,
    mutate,
    select_parents,
)

T = TypeVar("T", bound=RoutePoint)
FitnessFn = Callable[[Sequence[T]], float]
RouteEvaluator = Callable[[Sequence[T]], tuple[float, float]]
RouteDecoder = Callable[[Sequence[T]], list[list[T]]]


class GeneticAlgorithmTSP(Generic[T]):
    """Resolve o problema do caixeiro viajante (TSP) usando Algoritmo Genético.

    Evolui o código-base fornecido pela FIAP (permutações de pontos, Order
    Crossover, elitismo e avaliação de rota fechada), adicionando operadores
    configuráveis (seleção por torneio/roleta/top-k, crossover OX/PMX, mutação
    por inversão/troca, elitismo e histórico de convergência).

    Extensibilidade para a Parte 2 (restrições médicas e VRP):
    - ``fitness_fn``: substitui apenas o cálculo de aptidão (mantendo distância de 1 circuito).
    - ``route_evaluator``: recebe uma rota e retorna ``(custo_ou_distancia, fitness)``,
      atualizando também ``best_distance`` e o histórico de convergência com o custo real.
    - ``route_decoder``: transforma a permutação em sub-rotas (ex.: uma por veículo) para
      desenho colorido no visualizador Pygame quando ``visualization != "none"``.
    """

    def __init__(
        self,
        points: Sequence[T],
        config: GAConfig | None = None,
        *,
        distance_fn: DistanceFn | None = None,
        fitness_fn: FitnessFn[T] | None = None,
        route_evaluator: RouteEvaluator[T] | None = None,
        route_decoder: RouteDecoder[T] | None = None,
        closed_loop: bool = True,
    ) -> None:
        if fitness_fn is not None and route_evaluator is not None:
            raise ValueError(
                "Informe apenas 'fitness_fn' ou 'route_evaluator', não ambos."
            )

        self.points: list[T] = list(points)
        if len(self.points) > 1:
            try:
                has_duplicates = len(set(self.points)) != len(self.points)
            except TypeError:
                has_duplicates = False
            if has_duplicates:
                raise ValueError(
                    "points contém elementos duplicados; use coordenadas distintas "
                    "ou instâncias de DeliveryPoint com ids únicos."
                )

        self.config: GAConfig = config if config is not None else GAConfig()
        self.distance_fn: DistanceFn = (
            distance_fn
            if distance_fn is not None
            else get_distance_function(self.config.distance_metric)
        )
        self.custom_fitness_fn: FitnessFn[T] | None = fitness_fn
        self.route_evaluator: RouteEvaluator[T] | None = route_evaluator
        self.route_decoder: RouteDecoder[T] | None = route_decoder
        self.closed_loop: bool = closed_loop

        self._point_to_idx: dict[T, int] | None = None
        self._distance_matrix: list[list[float]] | None = None
        self._build_distance_cache()

    def _build_distance_cache(self) -> None:
        """Pré-calcula a matriz de distâncias entre pontos únicos para acelerar a avaliação."""
        n = len(self.points)
        if n <= 1:
            return
        try:
            self._point_to_idx = {point: idx for idx, point in enumerate(self.points)}
        except TypeError:
            return

        self._distance_matrix = [
            [
                0.0 if i == j else self.distance_fn(self.points[i], self.points[j])
                for j in range(n)
            ]
            for i in range(n)
        ]

    def route_distance(self, route: Sequence[T]) -> float:
        """Calcula a distância total de uma rota usando o cache de distâncias quando disponível."""
        n = len(route)
        if n <= 1:
            return 0.0

        if self._point_to_idx is not None and self._distance_matrix is not None:
            matrix = self._distance_matrix
            idx_map = self._point_to_idx
            indices = [idx_map[p] for p in route]
            total = 0.0
            limit = n if self.closed_loop else n - 1
            for i in range(limit):
                total += matrix[indices[i]][indices[(i + 1) % n]]
            return total

        return calculate_route_distance(
            route,
            distance_fn=self.distance_fn,
            closed_loop=self.closed_loop,
        )

    def evaluate_route(self, route: Sequence[T]) -> tuple[float, float]:
        """Retorna ``(distance_or_cost, fitness)`` para uma rota candidata."""
        if self.route_evaluator is not None:
            cost, fitness = self.route_evaluator(route)
            return float(cost), float(fitness)

        distance = self.route_distance(route)
        if self.custom_fitness_fn is not None:
            fitness = float(self.custom_fitness_fn(route))
        else:
            fitness = 1.0 / (distance + 1e-9)
        return distance, fitness

    def evolve(self) -> Iterator[GenerationSnapshot]:
        """Executa o algoritmo geração a geração, emitindo um ``GenerationSnapshot`` por passo.

        Ideal para visualizações em tempo real (como no Pygame), permitindo acompanhar
        as rotas candidatas sendo testadas e a evolução da distância sem duplicar o loop.
        """
        if len(self.points) <= 1:
            base_route = list(self.points)
            dist, fit = self.evaluate_route(base_route)
            yield GenerationSnapshot(
                generation=0,
                best_route=base_route,
                candidate_route=list(base_route),
                best_distance=dist,
                avg_distance=dist,
                best_fitness=fit,
                initial_best_distance=dist,
                improvement_pct=0.0,
                best_distance_history=[dist],
                avg_distance_history=[dist],
                finished=True,
            )
            return

        rng = random.Random(self.config.seed)
        population = generate_random_population(
            self.points,
            self.config.population_size,
            fixed_start=self.config.fixed_start,
            rng=rng,
        )

        distances, fitness_values = self._evaluate_population(population)
        population, fitness_values, distances = self._sort_with_distances(
            population, fitness_values, distances
        )

        initial_best_distance = distances[0]
        overall_best_route = list(population[0])
        overall_best_distance = distances[0]
        overall_best_fitness = fitness_values[0]

        best_distance_history = [overall_best_distance]
        avg_distance_history = [sum(distances) / len(distances)]

        yield GenerationSnapshot(
            generation=0,
            best_route=list(overall_best_route),
            candidate_route=self._pick_candidate_route(population, overall_best_route),
            best_distance=overall_best_distance,
            avg_distance=avg_distance_history[-1],
            best_fitness=overall_best_fitness,
            initial_best_distance=initial_best_distance,
            improvement_pct=0.0,
            best_distance_history=list(best_distance_history),
            avg_distance_history=list(avg_distance_history),
            finished=False,
        )

        stagnation_counter = 0

        for generation in range(1, self.config.generations + 1):
            # 1. Elitismo: preserva os melhores indivíduos sem alteração
            next_population: list[list[T]] = [
                list(route) for route in population[: self.config.elitism_size]
            ]

            # 2. Seleção, Crossover e Mutação até completar a nova geração
            while len(next_population) < self.config.population_size:
                parent1, parent2 = select_parents(
                    population,
                    fitness_values,
                    method=self.config.selection_method,
                    tournament_size=self.config.tournament_size,
                    top_k=self.config.top_k,
                    is_sorted=True,
                    rng=rng,
                )

                if rng.random() < self.config.crossover_rate:
                    child = crossover(
                        parent1,
                        parent2,
                        method=self.config.crossover_method,
                        fixed_start=self.config.fixed_start,
                        rng=rng,
                    )
                else:
                    child = list(parent1)

                child = mutate(
                    child,
                    self.config.mutation_rate,
                    method=self.config.mutation_method,
                    mutation_intensity=self.config.mutation_intensity,
                    fixed_start=self.config.fixed_start,
                    rng=rng,
                )

                next_population.append(child)

            population = next_population
            distances, fitness_values = self._evaluate_population(population)
            population, fitness_values, distances = self._sort_with_distances(
                population, fitness_values, distances
            )

            gen_best_fitness = fitness_values[0]
            gen_best_distance = distances[0]

            improvement_threshold = (
                overall_best_fitness * (1.0 + 1e-12)
                if overall_best_fitness > 0.0
                else overall_best_fitness + 1e-12
            )
            significant_improvement = gen_best_fitness > improvement_threshold

            if gen_best_fitness > overall_best_fitness:
                overall_best_fitness = gen_best_fitness
                overall_best_distance = gen_best_distance
                overall_best_route = list(population[0])

            if significant_improvement:
                stagnation_counter = 0
            else:
                stagnation_counter += 1

            best_distance_history.append(overall_best_distance)
            avg_distance = sum(distances) / len(distances)
            avg_distance_history.append(avg_distance)

            stopped_by_stagnation = (
                self.config.stagnation_limit is not None
                and stagnation_counter >= self.config.stagnation_limit
            )
            is_last = generation == self.config.generations or stopped_by_stagnation
            improvement_pct = (
                (initial_best_distance - overall_best_distance)
                / initial_best_distance
                * 100.0
                if initial_best_distance > 0.0
                else 0.0
            )

            yield GenerationSnapshot(
                generation=generation,
                best_route=list(overall_best_route),
                candidate_route=self._pick_candidate_route(
                    population, overall_best_route
                ),
                best_distance=overall_best_distance,
                avg_distance=avg_distance,
                best_fitness=overall_best_fitness,
                initial_best_distance=initial_best_distance,
                improvement_pct=improvement_pct,
                best_distance_history=list(best_distance_history),
                avg_distance_history=list(avg_distance_history),
                finished=is_last,
            )

            if stopped_by_stagnation:
                break

    def _run_headless(self) -> GAResult:
        """Executa o ciclo evolutivo completo sem abrir interface gráfica."""
        last_snapshot: GenerationSnapshot | None = None
        for snapshot in self.evolve():
            last_snapshot = snapshot

        assert last_snapshot is not None
        return GAResult(
            best_route=last_snapshot.best_route,
            best_distance=last_snapshot.best_distance,
            best_fitness=last_snapshot.best_fitness,
            initial_best_distance=last_snapshot.initial_best_distance,
            improvement_pct=last_snapshot.improvement_pct,
            generations_run=last_snapshot.generation,
            best_distance_history=last_snapshot.best_distance_history,
            avg_distance_history=last_snapshot.avg_distance_history,
        )

    def run(self) -> GAResult:
        """Executa o ciclo evolutivo completo e retorna a melhor rota encontrada.

        Se ``config.visualization`` for ``"live"`` ou ``"final"``, abre a janela
        interativa em Pygame no modo correspondente.
        """
        if self.config.visualization != "none":
            from route_optimizer.visualizer import RouteVisualizer

            visualizer = RouteVisualizer(
                self.points,
                config=self.config,
                mode=self.config.visualization,
                fps=self.config.visualization_fps,
                distance_fn=self.distance_fn,
                fitness_fn=self.custom_fitness_fn,
                route_evaluator=self.route_evaluator,
                route_decoder=self.route_decoder,
                closed_loop=self.closed_loop,
            )
            return visualizer.run()

        return self._run_headless()

    @staticmethod
    def _pick_candidate_route(
        population: Sequence[list[T]], best_route: Sequence[T]
    ) -> list[T]:
        """Seleciona uma rota alternativa da população para exibir sendo testada."""
        for candidate in population[1:]:
            if candidate != best_route:
                return list(candidate)
        return list(population[1]) if len(population) > 1 else list(best_route)

    def _evaluate_population(
        self, population: Sequence[list[T]]
    ) -> tuple[list[float], list[float]]:
        distances: list[float] = []
        fitness_values: list[float] = []
        for route in population:
            dist, fit = self.evaluate_route(route)
            distances.append(dist)
            fitness_values.append(fit)
        return distances, fitness_values

    @staticmethod
    def _sort_with_distances(
        population: Sequence[list[T]],
        fitness_values: Sequence[float],
        distances: Sequence[float],
    ) -> tuple[list[list[T]], list[float], list[float]]:
        indices = sorted(
            range(len(population)),
            key=lambda idx: fitness_values[idx],
            reverse=True,
        )
        sorted_pop = [population[idx] for idx in indices]
        sorted_fit = [fitness_values[idx] for idx in indices]
        sorted_dist = [distances[idx] for idx in indices]
        return sorted_pop, sorted_fit, sorted_dist


def optimize_route(
    points: Sequence[T],
    config: GAConfig | None = None,
    *,
    distance_fn: DistanceFn | None = None,
    fitness_fn: FitnessFn[T] | None = None,
    route_evaluator: RouteEvaluator[T] | None = None,
    route_decoder: RouteDecoder[T] | None = None,
    closed_loop: bool = True,
) -> GAResult:
    """Função utilitária para executar o ``GeneticAlgorithmTSP`` em uma chamada."""
    solver = GeneticAlgorithmTSP(
        points,
        config=config,
        distance_fn=distance_fn,
        fitness_fn=fitness_fn,
        route_evaluator=route_evaluator,
        route_decoder=route_decoder,
        closed_loop=closed_loop,
    )
    return solver.run()


def nearest_neighbor_route(
    points: Sequence[T],
    *,
    distance_fn: DistanceFn = calculate_euclidean_distance,
    start_index: int = 0,
) -> list[T]:
    """Constrói uma rota heurística gulosa (Vizinho Mais Próximo) para comparação de baseline."""
    if len(points) <= 1:
        return list(points)
    if not 0 <= start_index < len(points):
        raise ValueError("start_index fora dos limites de points.")

    unvisited = list(points)
    current = unvisited.pop(start_index)
    route = [current]

    while unvisited:
        nearest_idx = min(
            range(len(unvisited)),
            key=lambda idx: distance_fn(current, unvisited[idx]),
        )
        current = unvisited.pop(nearest_idx)
        route.append(current)

    return route
