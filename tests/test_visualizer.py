import os
import unittest
from unittest.mock import patch

from route_optimizer import (
    AVAILABLE_DATASETS,
    DEFAULT_PROBLEMS,
    MEDICAL_ROUTES_SAMPLE,
    GAConfig,
    GeneticAlgorithmTSP,
    RouteVisualizer,
    calculate_haversine_distance,
    calculate_multi_route_distance,
    load_dataset,
    optimize_route,
    project_points_to_canvas,
    visualize_final,
    visualize_live,
)
from route_optimizer.visualizer import build_arg_parser


class VisualizerTest(unittest.TestCase):
    def setUp(self):
        self._prev_driver = os.environ.get("SDL_VIDEODRIVER")
        os.environ["SDL_VIDEODRIVER"] = "dummy"

    def tearDown(self):
        if self._prev_driver is None:
            os.environ.pop("SDL_VIDEODRIVER", None)
        else:
            os.environ["SDL_VIDEODRIVER"] = self._prev_driver

    def test_evolve_matches_run_exactly(self):
        points = DEFAULT_PROBLEMS[10]
        config = GAConfig(population_size=40, generations=25, seed=99)

        snapshots = list(GeneticAlgorithmTSP(points, config=config).evolve())
        result = GeneticAlgorithmTSP(points, config=config).run()

        self.assertEqual(len(snapshots), 26)  # geração 0 .. 25
        self.assertFalse(snapshots[0].finished)
        self.assertTrue(snapshots[-1].finished)
        self.assertEqual(snapshots[-1].best_route, result.best_route)
        self.assertAlmostEqual(snapshots[-1].best_distance, result.best_distance)
        self.assertEqual(set(snapshots[0].candidate_route), set(points))

    def test_project_points_respects_bounds_and_geographic_orientation(self):
        rect = (100, 50, 600, 400)
        padding = 30
        positions = project_points_to_canvas(
            MEDICAL_ROUTES_SAMPLE,
            rect,
            metric="haversine",
            padding=padding,
        )

        self.assertEqual(len(positions), len(MEDICAL_ROUTES_SAMPLE))
        for x, y in positions.values():
            self.assertGreaterEqual(x, rect[0] + padding - 1)
            self.assertLessEqual(x, rect[0] + rect[2] - padding + 1)
            self.assertGreaterEqual(y, rect[1] + padding - 1)
            self.assertLessEqual(y, rect[1] + rect[3] - padding + 1)

        # Santana (-23.5015) está ao Norte de Santo Amaro (-23.6528) -> menor Y na tela
        santana = next(p for p in MEDICAL_ROUTES_SAMPLE if p.id == "UPA-06")
        santo_amaro = next(p for p in MEDICAL_ROUTES_SAMPLE if p.id == "UPA-09")
        self.assertLess(positions[santana][1], positions[santo_amaro][1])

        # Tatuapé (-46.5764) está a Leste do Hospital Universitário (-46.7406) -> maior X na tela
        tatuape = next(p for p in MEDICAL_ROUTES_SAMPLE if p.id == "HMT-07")
        hu = next(p for p in MEDICAL_ROUTES_SAMPLE if p.id == "HU-00")
        self.assertGreater(positions[tatuape][0], positions[hu][0])

    def test_visualize_live_renders_frames_headless(self):
        config = GAConfig(
            population_size=40,
            generations=20,
            distance_metric="haversine",
            fixed_start=True,
            seed=42,
        )
        result = visualize_live(
            MEDICAL_ROUTES_SAMPLE,
            config=config,
            fps=60,
            max_frames=8,
        )
        self.assertEqual(result.best_route[0], MEDICAL_ROUTES_SAMPLE[0])
        # Frame 1 exibe geração 0 -> 8 frames exibem gerações 0..7
        self.assertEqual(result.generations_run, 7)
        self.assertLessEqual(result.best_distance, result.initial_best_distance)

        first_frame = visualize_live(
            MEDICAL_ROUTES_SAMPLE,
            config=config,
            fps=60,
            max_frames=1,
        )
        self.assertEqual(first_frame.generations_run, 0)

    def test_visualize_final_renders_completed_result_headless(self):
        config = GAConfig(
            population_size=50,
            generations=40,
            distance_metric="euclidean",
            seed=42,
        )
        result = visualize_final(
            DEFAULT_PROBLEMS[10],
            config=config,
            max_frames=2,
        )
        self.assertEqual(result.generations_run, 40)
        self.assertLess(result.best_distance, result.initial_best_distance)
        self.assertEqual(set(result.best_route), set(DEFAULT_PROBLEMS[10]))

    def test_invalid_mode_and_fps_raise_value_error(self):
        with self.assertRaises(ValueError):
            RouteVisualizer(DEFAULT_PROBLEMS[5], mode="unknown")
        with self.assertRaises(ValueError):
            RouteVisualizer(DEFAULT_PROBLEMS[5], fps=0)
        with self.assertRaises(ValueError):
            GAConfig(visualization="invalid")
        with self.assertRaises(ValueError):
            GAConfig(visualization_fps=0)

    def test_gaconfig_visualization_parameter_triggers_live_and_final(self):
        original_run = RouteVisualizer.run

        def limited_run(vis_self, *, max_frames=None):
            return original_run(vis_self, max_frames=5)

        with patch.object(RouteVisualizer, "run", limited_run):
            live_cfg = GAConfig(
                population_size=40,
                generations=20,
                distance_metric="haversine",
                fixed_start=True,
                visualization="live",
                visualization_fps=60,
                seed=42,
            )
            live_res = optimize_route(MEDICAL_ROUTES_SAMPLE, config=live_cfg)
            self.assertEqual(live_res.generations_run, 4)
            self.assertEqual(live_res.best_route[0], MEDICAL_ROUTES_SAMPLE[0])

            final_cfg = GAConfig(
                population_size=40,
                generations=30,
                visualization="final",
                seed=42,
            )
            final_res = GeneticAlgorithmTSP(
                DEFAULT_PROBLEMS[10], config=final_cfg, closed_loop=False
            ).run()
            self.assertEqual(final_res.generations_run, 30)
            self.assertLess(final_res.best_distance, final_res.initial_best_distance)

    def test_visualizer_supports_route_decoder_and_evaluator_live_and_zero_ref(self):
        def split_two_vehicles(route):
            depot = route[0]
            stops = route[1:]
            mid = len(stops) // 2
            return [[depot, *stops[:mid]], [depot, *stops[mid:]]]

        def multi_evaluator(route):
            total_km = calculate_multi_route_distance(
                split_two_vehicles(route), distance_fn=calculate_haversine_distance
            )
            return total_km, 1.0 / (total_km + 1e-9)

        config = GAConfig(
            population_size=40,
            generations=20,
            distance_metric="haversine",
            fixed_start=True,
            seed=42,
        )
        result = visualize_live(
            MEDICAL_ROUTES_SAMPLE,
            config=config,
            route_evaluator=multi_evaluator,
            route_decoder=split_two_vehicles,
            reference_distance=0.0,
            fps=60,
            max_frames=4,
        )
        self.assertEqual(result.generations_run, 3)
        self.assertEqual(result.best_route[0], MEDICAL_ROUTES_SAMPLE[0])

    def test_cli_datasets_and_arg_parser(self):
        parser = build_arg_parser()
        args = parser.parse_args(["--mode", "final", "--dataset", "att48", "--fps", "30"])
        self.assertEqual(args.mode, "final")
        self.assertEqual(args.dataset, "att48")
        self.assertEqual(args.fps, 30)

        for name in AVAILABLE_DATASETS:
            bundle = load_dataset(name)
            self.assertGreater(len(bundle.points), 0)
            self.assertIn(bundle.distance_metric, ("euclidean", "haversine"))
            self.assertIsInstance(bundle.fixed_start, bool)

        for bad_name in ("fiap_abc", "fiap99", "desconhecido"):
            with self.assertRaises(ValueError):
                load_dataset(bad_name)


if __name__ == "__main__":
    unittest.main()
