"""Operadores genéticos especializados para permutações no TSP.

Implementa inicialização de população, seleção (torneio, roleta e top-k),
crossover (Order Crossover - OX e Partially Mapped Crossover - PMX) e
mutação (inversão de segmento, troca aleatória e troca adjacente).
"""

from __future__ import annotations

import random
from typing import Sequence, TypeVar

T = TypeVar("T")


def generate_random_population(
    points: Sequence[T],
    population_size: int,
    *,
    fixed_start: bool = False,
    rng: random.Random | None = None,
) -> list[list[T]]:
    """Gera uma população inicial aleatória de rotas válidas (permutações).

    Quando ``fixed_start=True``, o primeiro ponto (``points[0]``) permanece
    fixo no índice 0 em todas as rotas — útil quando há um hospital/depósito
    central de partida e retorno.
    """
    if population_size < 1:
        raise ValueError("population_size deve ser maior ou igual a 1.")

    generator = rng if rng is not None else random
    base_points = list(points)
    if not base_points:
        return [[] for _ in range(population_size)]

    if fixed_start and len(base_points) > 1:
        origin = base_points[0]
        remaining = base_points[1:]
        return [
            [origin, *generator.sample(remaining, len(remaining))]
            for _ in range(population_size)
        ]

    return [
        generator.sample(base_points, len(base_points))
        for _ in range(population_size)
    ]


def tournament_selection(
    population: Sequence[list[T]],
    fitness_values: Sequence[float],
    *,
    tournament_size: int = 5,
    rng: random.Random | None = None,
) -> list[T]:
    """Seleciona um indivíduo por torneio (o de maior fitness entre ``k`` sorteados)."""
    _validate_population_and_fitness(population, fitness_values)
    generator = rng if rng is not None else random
    k = min(max(1, tournament_size), len(population))
    contender_indices = generator.sample(range(len(population)), k)
    winner_index = max(contender_indices, key=lambda idx: fitness_values[idx])
    return list(population[winner_index])


def roulette_wheel_selection(
    population: Sequence[list[T]],
    fitness_values: Sequence[float],
    *,
    rng: random.Random | None = None,
) -> list[T]:
    """Seleciona um indivíduo com probabilidade proporcional ao fitness (roleta)."""
    _validate_population_and_fitness(population, fitness_values)
    generator = rng if rng is not None else random

    min_fitness = min(fitness_values)
    if min_fitness <= 0.0:
        weights = [value - min_fitness + 1e-9 for value in fitness_values]
    else:
        weights = list(fitness_values)

    selected = generator.choices(population, weights=weights, k=1)[0]
    return list(selected)


def top_k_selection(
    population: Sequence[list[T]],
    fitness_values: Sequence[float],
    *,
    top_k: int = 10,
    is_sorted: bool = False,
    rng: random.Random | None = None,
) -> list[T]:
    """Seleciona aleatoriamente um indivíduo dentre os ``top_k`` melhores da população.

    Quando ``is_sorted=True`` (população já ordenada do maior fitness para o menor),
    evita reordenação redundante e opera em tempo O(1).
    """
    _validate_population_and_fitness(population, fitness_values)
    generator = rng if rng is not None else random

    k = min(max(1, top_k), len(population))
    if is_sorted:
        return list(population[generator.randrange(k)])

    ranked_indices = sorted(
        range(len(population)),
        key=lambda idx: fitness_values[idx],
        reverse=True,
    )
    chosen_index = generator.choice(ranked_indices[:k])
    return list(population[chosen_index])


def select_parents(
    population: Sequence[list[T]],
    fitness_values: Sequence[float],
    *,
    method: str = "tournament",
    tournament_size: int = 5,
    top_k: int = 10,
    is_sorted: bool = False,
    rng: random.Random | None = None,
) -> tuple[list[T], list[T]]:
    """Seleciona um par de pais usando o método de seleção configurado."""
    if method == "tournament":
        parent1 = tournament_selection(
            population, fitness_values, tournament_size=tournament_size, rng=rng
        )
        parent2 = tournament_selection(
            population, fitness_values, tournament_size=tournament_size, rng=rng
        )
        return parent1, parent2

    if method == "roulette":
        parent1 = roulette_wheel_selection(population, fitness_values, rng=rng)
        parent2 = roulette_wheel_selection(population, fitness_values, rng=rng)
        return parent1, parent2

    if method == "top_k":
        parent1 = top_k_selection(
            population, fitness_values, top_k=top_k, is_sorted=is_sorted, rng=rng
        )
        parent2 = top_k_selection(
            population, fitness_values, top_k=top_k, is_sorted=is_sorted, rng=rng
        )
        return parent1, parent2

    raise ValueError(f"Método de seleção desconhecido: {method!r}.")


def order_crossover(
    parent1: Sequence[T],
    parent2: Sequence[T],
    *,
    fixed_start: bool = False,
    rng: random.Random | None = None,
) -> list[T]:
    """Executa o Order Crossover (OX) preservando uma permutação válida de pontos.

    Baseado no código-base da FIAP, com preenchimento circular padrão de OX em
    tempo O(n) e suporte opcional a ponto inicial fixo (``fixed_start=True``).
    """
    _validate_parents(parent1, parent2)
    if fixed_start and len(parent1) > 1:
        child_tail = _order_crossover_core(parent1[1:], parent2[1:], rng=rng)
        return [parent1[0], *child_tail]
    return _order_crossover_core(parent1, parent2, rng=rng)


def _order_crossover_core(
    parent1: Sequence[T],
    parent2: Sequence[T],
    *,
    rng: random.Random | None = None,
) -> list[T]:
    length = len(parent1)
    if length <= 2:
        return list(parent1)

    generator = rng if rng is not None else random
    start = generator.randint(0, length - 1)
    end = generator.randint(start + 1, length)

    child: list[T | None] = [None] * length
    segment = parent1[start:end]
    child[start:end] = segment
    segment_set = set(segment)

    ordered_parent2 = [*parent2[end:], *parent2[:end]]
    remaining_genes = [gene for gene in ordered_parent2 if gene not in segment_set]
    remaining_positions = [*range(end, length), *range(0, start)]

    for position, gene in zip(remaining_positions, remaining_genes):
        child[position] = gene

    return child  # type: ignore[return-value]


def pmx_crossover(
    parent1: Sequence[T],
    parent2: Sequence[T],
    *,
    fixed_start: bool = False,
    rng: random.Random | None = None,
) -> list[T]:
    """Executa o Partially Mapped Crossover (PMX) para permutações de rotas."""
    _validate_parents(parent1, parent2)
    if fixed_start and len(parent1) > 1:
        child_tail = _pmx_crossover_core(parent1[1:], parent2[1:], rng=rng)
        return [parent1[0], *child_tail]
    return _pmx_crossover_core(parent1, parent2, rng=rng)


def _pmx_crossover_core(
    parent1: Sequence[T],
    parent2: Sequence[T],
    *,
    rng: random.Random | None = None,
) -> list[T]:
    length = len(parent1)
    if length <= 2:
        return list(parent1)

    generator = rng if rng is not None else random
    start = generator.randint(0, length - 1)
    end = generator.randint(start + 1, length)

    child: list[T | None] = [None] * length
    child[start:end] = parent1[start:end]
    in_child = set(parent1[start:end])
    parent2_index = {gene: idx for idx, gene in enumerate(parent2)}

    for idx in range(start, end):
        gene = parent2[idx]
        if gene in in_child:
            continue
        pos = idx
        while start <= pos < end:
            mapped_gene = parent1[pos]
            pos = parent2_index[mapped_gene]
        child[pos] = gene
        in_child.add(gene)

    for idx in range(length):
        if child[idx] is None:
            child[idx] = parent2[idx]

    return child  # type: ignore[return-value]


def crossover(
    parent1: Sequence[T],
    parent2: Sequence[T],
    *,
    method: str = "ox",
    fixed_start: bool = False,
    rng: random.Random | None = None,
) -> list[T]:
    """Aplica o operador de crossover escolhido (``"ox"`` ou ``"pmx"``)."""
    if method == "ox":
        return order_crossover(parent1, parent2, fixed_start=fixed_start, rng=rng)
    if method == "pmx":
        return pmx_crossover(parent1, parent2, fixed_start=fixed_start, rng=rng)
    raise ValueError(f"Método de crossover desconhecido: {method!r}.")


def inversion_mutation(
    route: Sequence[T],
    mutation_rate: float,
    *,
    mutation_intensity: int = 1,
    fixed_start: bool = False,
    rng: random.Random | None = None,
) -> list[T]:
    """Aplica mutação por inversão de subsegmento (semelhante a um movimento 2-opt).

    Atende ao aprimoramento sugerido no código-base da FIAP de inverter trechos
    da rota com intensidade configurável, eliminando cruzamentos de arestas.
    """
    mutated = list(route)
    start_offset = 1 if fixed_start else 0
    if len(mutated) - start_offset < 2 or mutation_rate <= 0.0:
        return mutated

    generator = rng if rng is not None else random
    if generator.random() < mutation_rate:
        for _ in range(max(1, mutation_intensity)):
            idx1, idx2 = sorted(generator.sample(range(start_offset, len(mutated)), 2))
            mutated[idx1 : idx2 + 1] = reversed(mutated[idx1 : idx2 + 1])

    return mutated


def swap_mutation(
    route: Sequence[T],
    mutation_rate: float,
    *,
    mutation_intensity: int = 1,
    fixed_start: bool = False,
    rng: random.Random | None = None,
) -> list[T]:
    """Aplica mutação trocando duas posições aleatórias distintas da rota."""
    mutated = list(route)
    start_offset = 1 if fixed_start else 0
    if len(mutated) - start_offset < 2 or mutation_rate <= 0.0:
        return mutated

    generator = rng if rng is not None else random
    if generator.random() < mutation_rate:
        for _ in range(max(1, mutation_intensity)):
            idx1, idx2 = generator.sample(range(start_offset, len(mutated)), 2)
            mutated[idx1], mutated[idx2] = mutated[idx2], mutated[idx1]

    return mutated


def adjacent_swap_mutation(
    route: Sequence[T],
    mutation_rate: float,
    *,
    mutation_intensity: int = 1,
    fixed_start: bool = False,
    rng: random.Random | None = None,
) -> list[T]:
    """Aplica mutação trocando duas cidades adjacentes (operador original da FIAP)."""
    mutated = list(route)
    start_offset = 1 if fixed_start else 0
    if len(mutated) - start_offset < 2 or mutation_rate <= 0.0:
        return mutated

    generator = rng if rng is not None else random
    if generator.random() < mutation_rate:
        for _ in range(max(1, mutation_intensity)):
            idx = generator.randint(start_offset, len(mutated) - 2)
            mutated[idx], mutated[idx + 1] = mutated[idx + 1], mutated[idx]

    return mutated


def mutate(
    route: Sequence[T],
    mutation_rate: float,
    *,
    method: str = "inversion",
    mutation_intensity: int = 1,
    fixed_start: bool = False,
    rng: random.Random | None = None,
) -> list[T]:
    """Aplica o operador de mutação escolhido (``"inversion"``, ``"swap"`` ou ``"adjacent_swap"``)."""
    if method == "inversion":
        return inversion_mutation(
            route,
            mutation_rate,
            mutation_intensity=mutation_intensity,
            fixed_start=fixed_start,
            rng=rng,
        )
    if method == "swap":
        return swap_mutation(
            route,
            mutation_rate,
            mutation_intensity=mutation_intensity,
            fixed_start=fixed_start,
            rng=rng,
        )
    if method == "adjacent_swap":
        return adjacent_swap_mutation(
            route,
            mutation_rate,
            mutation_intensity=mutation_intensity,
            fixed_start=fixed_start,
            rng=rng,
        )
    raise ValueError(f"Método de mutação desconhecido: {method!r}.")


def _validate_population_and_fitness(
    population: Sequence[list[T]],
    fitness_values: Sequence[float],
) -> None:
    if not population:
        raise ValueError("population não pode estar vazia.")
    if len(population) != len(fitness_values):
        raise ValueError("population e fitness_values devem ter o mesmo tamanho.")


def _validate_parents(parent1: Sequence[T], parent2: Sequence[T]) -> None:
    if len(parent1) != len(parent2):
        raise ValueError("parent1 e parent2 devem ter o mesmo comprimento.")
