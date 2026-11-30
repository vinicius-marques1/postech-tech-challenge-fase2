import math
import unittest

from route_optimizer import (
    ATT48_LOCATIONS,
    DEFAULT_PROBLEMS,
    MEDICAL_ROUTES_SAMPLE,
    GAConfig,
    GeneticAlgorithmTSP,
    calculate_haversine_distance,
    calculate_multi_route_distance,
    calculate_route_distance,
    get_att48_optimal_route,
    nearest_neighbor_route,
    optimize_route,
)


class GeneticAlgorithmTSPTest(unittest.TestCase):
    def test_reproducibility_with_seed(self):
        points = DEFAULT_PROBLEMS[10]
        config = GAConfig(population_size=60, generations=80, seed=42)

        result1 = optimize_route(points, config=config)
        result2 = optimize_route(points, config=config)

        self.assertEqual(result1.best_route, result2.best_route)
        self.assertAlmostEqual(result1.best_distance, result2.best_distance)
        self.assertEqual(result1.best_distance_history, result2.best_distance_history)

    def test_elitism_guarantees_non_increasing_best_distance(self):
        points = DEFAULT_PROBLEMS[15]
        config = GAConfig(
            population_size=80,
            generations=100,
            elitism_size=2,
            seed=7,
        )
        result = optimize_route(points, config=config)

        for prev, curr in zip(
            result.best_distance_history, result.best_distance_history[1:]
        ):
            self.assertLessEqual(curr, prev + 1e-9)

    def test_elitism_zero_keeps_history_synced_with_best_distance(self):
        points = DEFAULT_PROBLEMS[10]
        config = GAConfig(
            population_size=40,
            generations=60,
            elitism_size=0,
            mutation_rate=0.5,
            seed=42,
        )
        result = optimize_route(points, config=config)
        self.assertAlmostEqual(result.best_distance_history[-1], result.best_distance)
        for prev, curr in zip(
            result.best_distance_history, result.best_distance_history[1:]
        ):
            self.assertLessEqual(curr, prev + 1e-9)

    def test_duplicate_points_raise_value_error(self):
        duplicated = [(0, 0), (10, 10), (0, 0), (5, 5)]
        with self.assertRaises(ValueError):
            GeneticAlgorithmTSP(duplicated)

    def test_finds_exact_optimal_tour_on_regular_polygon(self):
        # 12 pontos distribuídos sobre um círculo de raio 100:
        # a rota ótima é obrigatoriamente percorrer os vértices em ordem angular.
        n = 12
        radius = 100.0
        circle_points = [
            (
                radius * math.cos(2.0 * math.pi * i / n),
                radius * math.sin(2.0 * math.pi * i / n),
            )
            for i in range(n)
        ]
        optimal_distance = calculate_route_distance(circle_points)

        # Embaralha a ordem de entrada
        shuffled = [circle_points[(i * 5) % n] for i in range(n)]
        config = GAConfig(
            population_size=100,
            generations=250,
            mutation_rate=0.25,
            elitism_size=2,
            seed=42,
        )
        result = optimize_route(shuffled, config=config)

        self.assertAlmostEqual(result.best_distance, optimal_distance, places=4)
        self.assertEqual(set(result.best_route), set(circle_points))

    def test_optimizes_fiap_default_15_cities_problem(self):
        points = DEFAULT_PROBLEMS[15]
        config = GAConfig(
            population_size=120,
            generations=250,
            mutation_rate=0.25,
            elitism_size=2,
            seed=42,
        )
        result = optimize_route(points, config=config)

        nn_route = nearest_neighbor_route(points)
        nn_distance = calculate_route_distance(nn_route)

        self.assertEqual(len(result.best_route), len(points))
        self.assertEqual(set(result.best_route), set(points))
        self.assertGreater(result.improvement_pct, 30.0)
        self.assertLessEqual(result.best_distance, nn_distance)

    def test_optimizes_fiap_att48_benchmark(self):
        optimal_distance = calculate_route_distance(get_att48_optimal_route())
        config = GAConfig(
            population_size=150,
            generations=400,
            crossover_rate=0.9,
            mutation_rate=0.35,
            elitism_size=3,
            selection_method="tournament",
            tournament_size=5,
            crossover_method="ox",
            mutation_method="inversion",
            seed=42,
        )
        result = optimize_route(ATT48_LOCATIONS, config=config)

        self.assertEqual(len(result.best_route), 48)
        self.assertEqual(set(result.best_route), set(ATT48_LOCATIONS))
        self.assertGreater(result.improvement_pct, 70.0)
        # Deve ficar muito próximo ao ótimo conhecido (~33523.7)
        self.assertLess(result.best_distance, optimal_distance * 1.05)

    def test_medical_routes_with_haversine_and_fixed_depot(self):
        depot = MEDICAL_ROUTES_SAMPLE[0]
        config = GAConfig(
            population_size=100,
            generations=200,
            mutation_rate=0.25,
            elitism_size=2,
            distance_metric="haversine",
            fixed_start=True,
            seed=42,
        )
        result = optimize_route(MEDICAL_ROUTES_SAMPLE, config=config)

        nn_route = nearest_neighbor_route(
            MEDICAL_ROUTES_SAMPLE,
            distance_fn=calculate_haversine_distance,
            start_index=0,
        )
        nn_distance = calculate_route_distance(
            nn_route, distance_fn=calculate_haversine_distance
        )

        self.assertEqual(result.best_route[0], depot)
        self.assertEqual(set(result.best_route), set(MEDICAL_ROUTES_SAMPLE))
        self.assertGreater(result.improvement_pct, 20.0)
        self.assertLess(result.best_distance, nn_distance)

    def test_all_operator_combinations_run_and_improve_route(self):
        points = DEFAULT_PROBLEMS[10]
        combinations = [
            ("tournament", "ox", "inversion"),
            ("roulette", "ox", "swap"),
            ("top_k", "pmx", "adjacent_swap"),
            ("tournament", "pmx", "inversion"),
        ]
        for selection, crossover_m, mutation_m in combinations:
            with self.subTest(
                selection=selection, crossover=crossover_m, mutation=mutation_m
            ):
                config = GAConfig(
                    population_size=60,
                    generations=120,
                    selection_method=selection,
                    crossover_method=crossover_m,
                    mutation_method=mutation_m,
                    seed=10,
                )
                result = optimize_route(points, config=config)
                self.assertLess(result.best_distance, result.initial_best_distance)
                self.assertEqual(set(result.best_route), set(points))

    def test_stagnation_early_stopping(self):
        points = DEFAULT_PROBLEMS[5]
        config = GAConfig(
            population_size=40,
            generations=500,
            stagnation_limit=20,
            seed=42,
        )
        result = optimize_route(points, config=config)
        self.assertLess(result.generations_run, 500)

    def test_custom_fitness_hook_extensibility(self):
        points = MEDICAL_ROUTES_SAMPLE[:6]
        priority_stop = points[3]

        # Exemplo de extensão futura: bonifica se o ponto prioritário vier logo após o depósito
        def priority_aware_fitness(route):
            dist = calculate_route_distance(
                route, distance_fn=calculate_haversine_distance
            )
            penalty = 0.0 if route[1] == priority_stop else 200.0
            return 1.0 / (dist + penalty + 1e-9)

        config = GAConfig(
            population_size=60,
            generations=100,
            distance_metric="haversine",
            fixed_start=True,
            seed=42,
        )
        solver = GeneticAlgorithmTSP(
            points,
            config=config,
            fitness_fn=priority_aware_fitness,
        )
        result = solver.run()
        self.assertEqual(result.best_route[0], points[0])
        self.assertEqual(result.best_route[1], priority_stop)

    def test_route_evaluator_tracks_multi_route_cost_and_fitness(self):
        points = MEDICAL_ROUTES_SAMPLE[:7]

        def split_two_vehicles(route):
            depot = route[0]
            stops = route[1:]
            mid = len(stops) // 2
            return [[depot, *stops[:mid]], [depot, *stops[mid:]]]

        def multi_vehicle_evaluator(route):
            sub_routes = split_two_vehicles(route)
            total_km = calculate_multi_route_distance(
                sub_routes, distance_fn=calculate_haversine_distance
            )
            return total_km, 1.0 / (total_km + 1e-9)

        config = GAConfig(
            population_size=50,
            generations=60,
            distance_metric="haversine",
            fixed_start=True,
            seed=42,
        )
        result = optimize_route(
            points,
            config=config,
            route_evaluator=multi_vehicle_evaluator,
        )
        expected_km, expected_fit = multi_vehicle_evaluator(result.best_route)
        self.assertAlmostEqual(result.best_distance, expected_km)
        self.assertAlmostEqual(result.best_fitness, expected_fit)
        self.assertLessEqual(result.best_distance, result.initial_best_distance)

        with self.assertRaises(ValueError):
            GeneticAlgorithmTSP(
                points,
                config=config,
                fitness_fn=lambda r: 1.0,
                route_evaluator=multi_vehicle_evaluator,
            )

    def test_invalid_config_raises_value_error(self):
        with self.assertRaises(ValueError):
            GAConfig(population_size=1)
        with self.assertRaises(ValueError):
            GAConfig(mutation_rate=1.5)
        with self.assertRaises(ValueError):
            GAConfig(elitism_size=100, population_size=100)
        with self.assertRaises(ValueError):
            GAConfig(selection_method="invalid")
        with self.assertRaises(ValueError):
            GAConfig(crossover_method="invalid")
        with self.assertRaises(ValueError):
            GAConfig(mutation_method="invalid")

    def test_trivial_inputs_zero_or_one_point(self):
        for pts in ([], [(10, 20)]):
            result = optimize_route(pts, config=GAConfig(seed=1))
            self.assertEqual(result.best_route, pts)
            self.assertEqual(result.best_distance, 0.0)
            self.assertEqual(result.generations_run, 0)


if __name__ == "__main__":
    unittest.main()
