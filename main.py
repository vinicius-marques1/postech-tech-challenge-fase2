"""Ponto de entrada principal para executar a otimização de rotas médicas (TSP).

Altere as constantes de configuração abaixo (como DATASET, VISUALIZATION e
os operadores genéticos) e execute este arquivo diretamente no editor ou via:

    python main.py
"""

from route_optimizer import (
    DeliveryPoint,
    GAConfig,
    calculate_route_distance,
    get_distance_function,
    load_dataset,
    nearest_neighbor_route,
    optimize_route,
)

# =============================================================================
# CONFIGURAÇÕES PRINCIPAIS (altere aqui conforme desejar)
# =============================================================================
DATASET = "medical"  # Opções: "medical", "fiap5", "fiap10", "fiap12", "fiap15", "att48"

# Visualização em Pygame:
# - "live"  : acompanha ao vivo enquanto o algoritmo testa as melhores rotas
# - "final" : executa tudo antes e abre o mapa já com a rota final otimizada
# - "none"  : executa apenas no terminal (sem abrir janela)
VISUALIZATION = "live"
VISUALIZATION_FPS = 20

# Parâmetros do Algoritmo Genético
POPULATION_SIZE = 100
GENERATIONS = 200
CROSSOVER_RATE = 0.9
MUTATION_RATE = 0.25
ELITISM_SIZE = 2

# Operadores genéticos
SELECTION_METHOD = "tournament"  # Opções: "tournament", "roulette", "top_k"
CROSSOVER_METHOD = "ox"          # Opções: "ox", "pmx"
MUTATION_METHOD = "inversion"    # Opções: "inversion", "swap", "adjacent_swap"

SEED = 42
# =============================================================================


def main() -> None:
    bundle = load_dataset(DATASET)
    points = bundle.points
    distance_metric = bundle.distance_metric
    optimal_reference = bundle.reference_distance
    unit = "km" if distance_metric == "haversine" else "unid."

    config = GAConfig(
        population_size=POPULATION_SIZE,
        generations=GENERATIONS,
        crossover_rate=CROSSOVER_RATE,
        mutation_rate=MUTATION_RATE,
        elitism_size=ELITISM_SIZE,
        selection_method=SELECTION_METHOD,
        crossover_method=CROSSOVER_METHOD,
        mutation_method=MUTATION_METHOD,
        distance_metric=distance_metric,
        fixed_start=bundle.fixed_start,
        visualization=VISUALIZATION,
        visualization_fps=VISUALIZATION_FPS,
        seed=SEED,
    )

    result = optimize_route(points, config=config)

    distance_fn = get_distance_function(distance_metric)
    nn_route = nearest_neighbor_route(points, distance_fn=distance_fn, start_index=0)
    nn_distance = calculate_route_distance(nn_route, distance_fn=distance_fn)

    print("=" * 64)
    print(f"Dataset                : {DATASET} ({len(points)} pontos)")
    print(f"Visualização           : {VISUALIZATION}")
    print(
        f"Operadores             : {SELECTION_METHOD} | {CROSSOVER_METHOD.upper()} | {MUTATION_METHOD}"
    )
    print(f"Gerações executadas    : {result.generations_run}")
    print(f"Média inicial (gen 0)  : {result.avg_distance_history[0]:.2f} {unit}")
    print(f"Melhor inicial (gen 0) : {result.initial_best_distance:.2f} {unit}")
    print(f"Vizinho Mais Próximo   : {nn_distance:.2f} {unit}")
    print(f"Melhor rota (GA)       : {result.best_distance:.2f} {unit}")
    print(f"Melhoria vs inicial    : {result.improvement_pct:.1f}%")
    if optimal_reference is not None:
        gap = (result.best_distance / optimal_reference - 1.0) * 100.0
        print(f"Ótimo conhecido        : {optimal_reference:.2f} {unit} (gap: {gap:+.2f}%)")
    print("=" * 64)

    if result.best_route and isinstance(result.best_route[0], DeliveryPoint):
        print("\nSequência otimizada de entregas:")
        for idx, stop in enumerate(result.best_route, start=1):
            print(f"  {idx:2d}. [{stop.id}] {stop.name}")
        print(f"  Retorno para [{result.best_route[0].id}] {result.best_route[0].name}")


if __name__ == "__main__":
    main()
