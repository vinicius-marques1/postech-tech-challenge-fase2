import math
import unittest

from route_optimizer import (
    DeliveryPoint,
    calculate_distance,
    calculate_euclidean_distance,
    calculate_fitness,
    calculate_haversine_distance,
    calculate_multi_route_distance,
    calculate_route_distance,
    sort_population,
)


class FitnessAndDistanceTest(unittest.TestCase):
    def test_euclidean_distance_on_3_4_5_triangle(self):
        self.assertAlmostEqual(calculate_euclidean_distance((0, 0), (3, 4)), 5.0)
        self.assertAlmostEqual(
            calculate_distance((0, 0), (3, 4), metric="euclidean"), 5.0
        )

    def test_haversine_distance_between_sao_paulo_and_rio(self):
        sp = DeliveryPoint("SP", "São Paulo", -23.5505, -46.6333)
        rj = DeliveryPoint("RJ", "Rio de Janeiro", -22.9068, -43.1729)
        dist_km = calculate_haversine_distance(sp, rj)
        # Distância geodésica aproximada entre SP e RJ é ~357 km
        self.assertGreater(dist_km, 350.0)
        self.assertLess(dist_km, 365.0)

    def test_route_distance_closed_vs_open_loop(self):
        square = [(0, 0), (0, 10), (10, 10), (10, 0)]
        self.assertAlmostEqual(calculate_route_distance(square, closed_loop=True), 40.0)
        self.assertAlmostEqual(
            calculate_route_distance(square, closed_loop=False), 30.0
        )

    def test_route_distance_handles_small_inputs(self):
        self.assertEqual(calculate_route_distance([]), 0.0)
        self.assertEqual(calculate_route_distance([(5, 5)]), 0.0)
        self.assertAlmostEqual(calculate_route_distance([(0, 0), (3, 4)]), 10.0)

    def test_multi_route_distance_sums_subroutes(self):
        sub_routes = [
            [(0, 0), (3, 4)],          # ida e volta = 10.0
            [(0, 0), (0, 5), (0, 10)], # ida e volta = 20.0
        ]
        self.assertEqual(calculate_multi_route_distance([]), 0.0)
        self.assertAlmostEqual(
            calculate_multi_route_distance(sub_routes, closed_loop=True), 30.0
        )
        self.assertAlmostEqual(
            calculate_multi_route_distance(sub_routes, closed_loop=False), 15.0
        )

    def test_shorter_route_has_higher_fitness(self):
        # Quadrado em ordem ótima (perímetro 40) vs ordem cruzada em X (~48.28)
        good_route = [(0, 0), (0, 10), (10, 10), (10, 0)]
        crossed_route = [(0, 0), (10, 10), (0, 10), (10, 0)]

        good_dist = calculate_route_distance(good_route)
        crossed_dist = calculate_route_distance(crossed_route)
        self.assertLess(good_dist, crossed_dist)
        self.assertAlmostEqual(crossed_dist, 20.0 + 20.0 * math.sqrt(2))

        self.assertGreater(calculate_fitness(good_route), calculate_fitness(crossed_route))

    def test_sort_population_orders_best_first(self):
        pop = [[(0, 0), (10, 10)], [(0, 0), (1, 0)], [(0, 0), (5, 0)]]
        fits = [calculate_fitness(route) for route in pop]

        sorted_pop, sorted_fits = sort_population(pop, fits, higher_is_better=True)
        self.assertEqual(sorted_pop[0], [(0, 0), (1, 0)])
        self.assertEqual(sorted_pop[-1], [(0, 0), (10, 10)])
        self.assertEqual(sorted_fits, sorted(fits, reverse=True))


if __name__ == "__main__":
    unittest.main()
