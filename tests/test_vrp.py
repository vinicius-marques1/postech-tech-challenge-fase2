import unittest

from route_optimizer import (
    Delivery,
    DeliveryPriority,
    Depot,
    GAConfig,
    Vehicle,
    build_haversine_matrix,
    optimize_vrp,
)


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
            (5.0 if stop.delivery.priority == DeliveryPriority.CRITICAL else 1.0)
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


if __name__ == "__main__":
    unittest.main()
