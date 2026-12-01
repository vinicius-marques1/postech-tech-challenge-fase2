import random
import unittest

from route_optimizer import (
    DEFAULT_PROBLEMS,
    adjacent_swap_mutation,
    crossover,
    generate_random_population,
    inversion_mutation,
    mutate,
    order_crossover,
    pmx_crossover,
    roulette_wheel_selection,
    select_parents,
    swap_mutation,
    top_k_selection,
    tournament_selection,
)


class GeneticOperatorsTest(unittest.TestCase):
    def setUp(self):
        self.points = DEFAULT_PROBLEMS[10]
        self.rng = random.Random(42)

    def test_generate_random_population_creates_valid_permutations(self):
        pop = generate_random_population(self.points, 20, rng=self.rng)
        self.assertEqual(len(pop), 20)
        for route in pop:
            self.assertEqual(len(route), len(self.points))
            self.assertEqual(set(route), set(self.points))

    def test_generate_random_population_respects_fixed_start(self):
        pop = generate_random_population(
            self.points, 25, fixed_start=True, rng=self.rng
        )
        origin = self.points[0]
        for route in pop:
            self.assertEqual(route[0], origin)
            self.assertEqual(set(route), set(self.points))

    def test_selection_operators_favor_higher_fitness(self):
        pop = [[(0, 0)], [(1, 1)], [(2, 2)], [(3, 3)], [(4, 4)]]
        fitness = [1.0, 2.0, 3.0, 4.0, 1000.0]

        rng = random.Random(123)
        tourn_wins = sum(
            tournament_selection(pop, fitness, tournament_size=3, rng=rng) == [(4, 4)]
            for _ in range(200)
        )
        self.assertGreater(tourn_wins, 90)

        roulette_wins = sum(
            roulette_wheel_selection(pop, fitness, rng=rng) == [(4, 4)]
            for _ in range(200)
        )
        self.assertGreater(roulette_wins, 170)

        top1 = top_k_selection(pop, fitness, top_k=1, rng=rng)
        self.assertEqual(top1, [(4, 4)])

        sorted_pop = list(reversed(pop))
        sorted_fit = list(reversed(fitness))
        top1_fast = top_k_selection(
            sorted_pop, sorted_fit, top_k=1, is_sorted=True, rng=rng
        )
        self.assertEqual(top1_fast, [(4, 4)])

        for method in ("tournament", "roulette", "top_k"):
            p1, p2 = select_parents(pop, fitness, method=method, rng=rng)
            self.assertIn(p1, pop)
            self.assertIn(p2, pop)

    def test_order_and_pmx_crossover_produce_valid_permutations(self):
        parent1 = list(self.points)
        parent2 = list(reversed(self.points))
        original_p1 = list(parent1)
        original_p2 = list(parent2)

        for method in ("ox", "pmx"):
            for seed in range(30):
                rng = random.Random(seed)
                child = crossover(parent1, parent2, method=method, rng=rng)
                self.assertEqual(len(child), len(self.points))
                self.assertEqual(set(child), set(self.points))

        # Pais não devem ser modificados in-place
        self.assertEqual(parent1, original_p1)
        self.assertEqual(parent2, original_p2)

    def test_crossover_respects_fixed_start(self):
        origin = self.points[0]
        parent1 = [origin, *self.points[1:]]
        parent2 = [origin, *reversed(self.points[1:])]

        for fn in (order_crossover, pmx_crossover):
            for seed in range(20):
                child = fn(parent1, parent2, fixed_start=True, rng=random.Random(seed))
                self.assertEqual(child[0], origin)
                self.assertEqual(set(child), set(self.points))

    def test_mutations_preserve_permutation_and_respect_probability(self):
        route = list(self.points)
        original = list(route)

        for method in ("inversion", "swap", "adjacent_swap"):
            unchanged = mutate(route, 0.0, method=method, rng=random.Random(7))
            self.assertEqual(unchanged, original)

            mutated = mutate(
                route, 1.0, method=method, mutation_intensity=2, rng=random.Random(7)
            )
            self.assertEqual(len(mutated), len(route))
            self.assertEqual(set(mutated), set(route))
            self.assertEqual(route, original)

    def test_mutations_respect_fixed_start(self):
        origin = self.points[0]
        route = list(self.points)
        for fn in (inversion_mutation, swap_mutation, adjacent_swap_mutation):
            for seed in range(20):
                mutated = fn(
                    route,
                    1.0,
                    mutation_intensity=2,
                    fixed_start=True,
                    rng=random.Random(seed),
                )
                self.assertEqual(mutated[0], origin)
                self.assertEqual(set(mutated), set(route))


if __name__ == "__main__":
    unittest.main()
