import math
import sys
import unittest
from unittest.mock import patch

from route_optimizer import (
    Delivery,
    DeliveryPriority,
    Depot,
    GAConfig,
    Vehicle,
    build_haversine_matrix,
    optimize_vrp,
)
from route_optimizer.vrp import _best_partition


class GeographicMatrixTest(unittest.TestCase):
    def test_matrix_is_symmetric_and_uses_road_factor(self):
        coords = [(-23.56, -46.74), (-23.57, -46.70)]
        raw = build_haversine_matrix(coords, road_distance_factor=1.0)
        estimated = build_haversine_matrix(coords, road_distance_factor=1.25)

        self.assertEqual(raw[0][0], 0.0)
        self.assertAlmostEqual(raw[0][1], raw[1][0])
        self.assertAlmostEqual(estimated[0][1], raw[0][1] * 1.25)

    def test_invalid_geographic_inputs_are_rejected(self):
        with self.assertRaises(ValueError):
            build_haversine_matrix([(91.0, 0.0)])
        with self.assertRaises(ValueError):
            build_haversine_matrix([(0.0, 0.0)], road_distance_factor=0.9)


class VehicleRoutingTest(unittest.TestCase):
    def setUp(self):
        self.depot = Depot("DEP", "Central", -23.56, -46.74)
        self.deliveries = [
            Delivery(
                "A",
                "Hospital A",
                -23.57,
                -46.74,
                6.0,
                DeliveryPriority.CRITICAL,
            ),
            Delivery("B", "Hospital B", -23.55, -46.74, 6.0),
        ]
        self.config = GAConfig(
            population_size=12,
            generations=4,
            elitism_size=1,
            seed=42,
        )

    def test_assigns_every_delivery_once_and_includes_depot_return(self):
        result = optimize_vrp(
            self.depot,
            self.deliveries,
            [Vehicle("V1", "Van 1", 7.0, 20.0), Vehicle("V2", "Van 2", 7.0, 20.0)],
            self.config,
        )

        assigned_ids = [
            stop.delivery.id for route in result.routes for stop in route.stops
        ]
        self.assertTrue(result.feasible)
        self.assertCountEqual(assigned_ids, ["A", "B"])
        self.assertEqual(len(assigned_ids), len(set(assigned_ids)))
        self.assertEqual(len(result.routes), 2)
        self.assertGreater(result.routes[0].return_distance_km, 0.0)
        self.assertAlmostEqual(
            result.total_distance_km,
            sum(route.distance_km for route in result.routes),
        )
        expected_priority_distance = sum(
            (5.0 if stop.delivery.priority == DeliveryPriority.CRITICAL else 0.0)
            * stop.cumulative_distance_km
            for route in result.routes
            for stop in route.stops
        )
        self.assertAlmostEqual(
            result.weighted_priority_distance_km,
            expected_priority_distance,
        )

    def test_reports_capacity_and_autonomy_violations_in_best_effort_result(self):
        result = optimize_vrp(
            self.depot,
            self.deliveries,
            [Vehicle("V1", "Small van", 5.0, 1.0)],
            self.config,
        )

        self.assertFalse(result.feasible)
        self.assertCountEqual(
            {item.code for item in result.violations},
            {"capacity_exceeded", "autonomy_exceeded"},
        )
        self.assertEqual(result.served_deliveries, 2)

    def test_rejects_duplicate_delivery_ids_and_empty_fleet(self):
        duplicate = Delivery("A", "Duplicate", -23.58, -46.74, 1.0)
        with self.assertRaises(ValueError):
            optimize_vrp(
                self.depot,
                [self.deliveries[0], duplicate],
                [Vehicle("V1", "Van", 20.0, 100.0)],
                self.config,
            )
        with self.assertRaises(ValueError):
            optimize_vrp(self.depot, self.deliveries, [], self.config)

    def test_rejects_non_finite_total_delivery_demand(self):
        half_maximum = sys.float_info.max / 2
        small_demand = math.ulp(half_maximum) * 0.75
        deliveries = [
            Delivery("A", "A", -23.57, -46.74, half_maximum),
            Delivery("B", "B", -23.55, -46.74, half_maximum),
            Delivery("C", "C", -23.54, -46.74, small_demand),
        ]

        with self.assertRaisesRegex(ValueError, "soma das demandas deve ser finita"):
            optimize_vrp(
                self.depot,
                deliveries,
                [Vehicle("V1", "Van", sys.float_info.max, 100.0)],
                self.config,
            )

    def test_infeasible_candidate_cannot_outrank_feasible_candidate(self):
        depot = Depot("DEP", "Central", 0.0, 0.0)
        deliveries = [
            Delivery("A", "A", 0.0, 0.001, 2.00000001),
            Delivery("B", "B", 0.0, 0.002, 3.99999999),
            Delivery("C", "C", 0.0, 0.003, 4.0),
        ]
        feasible_order = ("A", "B", "C")
        slightly_infeasible_order = ("A", "C", "B")

        def controlled_population(points, population_size, *, fixed_start, rng):
            point_by_id = {point.id: point for point in points}
            return [
                [point_by_id[item_id] for item_id in ("DEP", *order)]
                for order in (feasible_order, slightly_infeasible_order)
            ]

        with patch(
            "route_optimizer.genetic_algorithm.generate_random_population",
            side_effect=controlled_population,
        ):
            result = optimize_vrp(
                depot,
                deliveries,
                [
                    Vehicle("V1", "Van 1", 6.0, 100.0),
                    Vehicle("V2", "Van 2", 4.0, 100.0),
                ],
                GAConfig(
                    population_size=2,
                    generations=1,
                    elitism_size=1,
                    crossover_rate=0.0,
                    mutation_rate=0.0,
                    seed=42,
                ),
                road_distance_factor=1.0,
            )

        self.assertTrue(result.feasible)
        self.assertEqual(
            sorted(route.load_kg for route in result.routes),
            [4.0, 6.0],
        )

    def test_partition_optimizes_weighted_arrival_plus_distance(self):
        depot = Depot("DEP", "Central", 0.0, 0.0)
        deliveries = [
            Delivery("A", "A", 0.0, 0.009, 1.0),
            Delivery("B", "B", 0.0, 0.0108, 1.0),
        ]

        result = optimize_vrp(
            depot,
            deliveries,
            [
                Vehicle("V1", "Van 1", 10.0, 10.0),
                Vehicle("V2", "Van 2", 10.0, 10.0),
            ],
            GAConfig(
                population_size=2,
                generations=1,
                elitism_size=1,
                crossover_rate=0.0,
                mutation_rate=0.0,
                seed=42,
            ),
            road_distance_factor=1.0,
        )

        self.assertTrue(result.feasible)
        self.assertEqual(len(result.routes), 1)
        self.assertEqual(len(result.routes[0].stops), 2)

    def test_regular_arrival_cost_does_not_inflate_fleet(self):
        depot = Depot("DEP", "Central", 0.0, 0.0)
        delivery_count = 10
        radius = 0.01
        deliveries = [
            Delivery(
                f"D{index:02d}",
                f"Clinic {index:02d}",
                radius * math.sin(2 * math.pi * index / delivery_count),
                radius * math.cos(2 * math.pi * index / delivery_count),
                1.0,
            )
            for index in range(delivery_count)
        ]
        vehicles = [
            Vehicle(f"V{index:02d}", f"Van {index:02d}", 20.0, 100.0)
            for index in range(delivery_count)
        ]

        def fixed_circle_order(points, population_size, *, fixed_start, rng):
            point_by_id = {point.id: point for point in points}
            route = [
                point_by_id["DEP"],
                *(point_by_id[item.id] for item in deliveries),
            ]
            return [route.copy() for _ in range(population_size)]

        with patch(
            "route_optimizer.genetic_algorithm.generate_random_population",
            side_effect=fixed_circle_order,
        ):
            result = optimize_vrp(
                depot,
                deliveries,
                vehicles,
                GAConfig(
                    population_size=4,
                    generations=1,
                    elitism_size=1,
                    crossover_rate=0.0,
                    mutation_rate=0.0,
                    seed=42,
                ),
                road_distance_factor=1.0,
            )

        self.assertTrue(result.feasible)
        self.assertEqual(len(result.routes), 1)
        self.assertEqual(result.weighted_priority_distance_km, 0.0)

    def test_partition_prefers_fewer_vehicles_when_costs_tie(self):
        depot = Depot("DEP", "Central", 0.0, 0.0)
        deliveries = [
            Delivery("A", "A", 0.0, -0.01, 1.0),
            Delivery("B", "B", 0.0, 0.01, 1.0),
        ]
        vehicles = [
            Vehicle("V1", "Van 1", 10.0, 100.0),
            Vehicle("V2", "Van 2", 10.0, 100.0),
        ]

        def fixed_order(points, population_size, *, fixed_start, rng):
            point_by_id = {point.id: point for point in points}
            route = [point_by_id[item_id] for item_id in ("DEP", "A", "B")]
            return [route.copy() for _ in range(population_size)]

        with patch(
            "route_optimizer.genetic_algorithm.generate_random_population",
            side_effect=fixed_order,
        ):
            result = optimize_vrp(
                depot,
                deliveries,
                vehicles,
                GAConfig(
                    population_size=2,
                    generations=1,
                    elitism_size=1,
                    crossover_rate=0.0,
                    mutation_rate=0.0,
                    seed=42,
                ),
                road_distance_factor=1.0,
            )

        self.assertTrue(result.feasible)
        self.assertEqual(len(result.routes), 1)

    def test_partition_cache_reuses_duplicate_delivery_orders(self):
        depot = Depot("DEP", "Central", 0.0, 0.0)
        deliveries = [
            Delivery("A", "A", 0.0, 0.01, 1.0),
            Delivery("B", "B", 0.0, 0.02, 1.0),
        ]

        def duplicate_population(points, population_size, *, fixed_start, rng):
            route = list(points)
            return [route.copy() for _ in range(population_size)]

        with (
            patch(
                "route_optimizer.genetic_algorithm.generate_random_population",
                side_effect=duplicate_population,
            ),
            patch(
                "route_optimizer.vrp._best_partition",
                wraps=_best_partition,
            ) as partitioner,
        ):
            optimize_vrp(
                depot,
                deliveries,
                [Vehicle("V1", "Van", 10.0, 100.0)],
                GAConfig(
                    population_size=4,
                    generations=3,
                    elitism_size=1,
                    crossover_rate=0.0,
                    mutation_rate=0.0,
                    seed=42,
                ),
            )

        self.assertEqual(partitioner.call_count, 1)


if __name__ == "__main__":
    unittest.main()
