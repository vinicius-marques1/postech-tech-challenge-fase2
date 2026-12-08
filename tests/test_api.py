import math
import sys
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from medical_routes_api.main import app


class OptimizeApiTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.payload = {
            "deposito": {
                "id": "DEP",
                "nome": "Central",
                "lat": -23.56,
                "lon": -46.74,
            },
            "veiculos": [
                {
                    "id": "V1",
                    "nome": "Van 1",
                    "capacidade_max_kg": 7,
                    "autonomia_max_km": 20,
                },
                {
                    "id": "V2",
                    "nome": "Van 2",
                    "capacidade_max_kg": 7,
                    "autonomia_max_km": 20,
                },
            ],
            "entregas": [
                {
                    "id": "A",
                    "destino": "Hospital A",
                    "lat": -23.57,
                    "lon": -46.74,
                    "demanda_kg": 6,
                    "prioridade": "critica",
                    "descricao_carga": "Insulina",
                },
                {
                    "id": "B",
                    "destino": "Hospital B",
                    "lat": -23.55,
                    "lon": -46.74,
                    "demanda_kg": 6,
                },
            ],
            "parametros_ag": {
                "tamanho_populacao": 12,
                "geracoes": 4,
                "elitismo": 1,
                "seed": 42,
            },
        }

    def test_returns_stable_contract_for_feasible_plan(self):
        response = self.client.post("/api/v1/routes/optimize", json=self.payload)

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["status"], "feasible")
        self.assertTrue(body["executavel"])
        self.assertEqual(body["resumo"]["entregas_atendidas"], 2)
        self.assertEqual(
            sorted(stop["entrega_id"] for route in body["rotas"] for stop in route["paradas"]),
            ["A", "B"],
        )
        self.assertIn("capacidade_max_kg", body["rotas"][0])
        self.assertEqual(
            body["deposito"],
            {"id": "DEP", "nome": "Central", "lat": -23.56, "lon": -46.74},
        )
        self.assertEqual(body["fator_distancia_viaria"], 1.25)
        stops = {
            stop["entrega_id"]: stop for route in body["rotas"] for stop in route["paradas"]
        }
        self.assertEqual(stops["A"]["demanda_kg"], 6)
        self.assertEqual(stops["A"]["descricao_carga"], "Insulina")
        self.assertIsNone(stops["B"]["descricao_carga"])
        self.assertEqual(
            set(body["resumo"]),
            {
                "distancia_total_km",
                "veiculos_utilizados",
                "total_entregas",
                "entregas_atendidas",
                "entregas_criticas",
                "distancia_ponderada_prioridade_km",
                "restricoes_violadas",
            },
        )
        self.assertGreater(body["tempo_execucao_ms"], 0.0)

    def test_returns_diagnostic_for_non_feasible_scenario(self):
        self.payload["veiculos"] = [
            {
                "id": "V1",
                "nome": "Small van",
                "capacidade_max_kg": 5,
                "autonomia_max_km": 1,
            }
        ]
        response = self.client.post("/api/v1/routes/optimize", json=self.payload)

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["status"], "no_feasible_solution_found")
        self.assertFalse(body["executavel"])
        self.assertTrue(body["resumo"]["restricoes_violadas"])

    def test_rejects_invalid_coordinates_and_duplicate_ids(self):
        invalid_coordinate = dict(self.payload)
        invalid_coordinate["deposito"] = {
            **self.payload["deposito"],
            "lat": 91,
        }
        response = self.client.post(
            "/api/v1/routes/optimize", json=invalid_coordinate
        )
        self.assertEqual(response.status_code, 422)

        duplicate_ids = dict(self.payload)
        duplicate_ids["entregas"] = [
            self.payload["entregas"][0],
            {**self.payload["entregas"][1], "id": "A"},
        ]
        response = self.client.post("/api/v1/routes/optimize", json=duplicate_ids)
        self.assertEqual(response.status_code, 422)

    def test_rejects_overflowing_aggregate_demand(self):
        self.payload["entregas"] = [
            {**self.payload["entregas"][0], "demanda_kg": 1e308},
            {**self.payload["entregas"][1], "demanda_kg": 1e308},
        ]
        response = self.client.post("/api/v1/routes/optimize", json=self.payload)

        self.assertEqual(response.status_code, 422)
        self.assertIn("soma das demandas deve ser finita", response.json()["detail"])

    def test_rejects_demand_that_overflows_only_after_reordering(self):
        half_maximum = sys.float_info.max / 2
        small_demand = math.ulp(half_maximum) * 0.75
        self.payload["veiculos"] = [
            {
                "id": "V1",
                "nome": "Van",
                "capacidade_max_kg": sys.float_info.max,
                "autonomia_max_km": 100,
            }
        ]
        self.payload["entregas"] = [
            {**self.payload["entregas"][0], "demanda_kg": half_maximum},
            {**self.payload["entregas"][1], "demanda_kg": half_maximum},
            {
                **self.payload["entregas"][0],
                "id": "C",
                "destino": "Hospital C",
                "demanda_kg": small_demand,
            },
        ]

        def overflowing_order(points, population_size, *, fixed_start, rng):
            point_by_id = {point.id: point for point in points}
            route = [point_by_id[item_id] for item_id in ("DEP", "A", "C", "B")]
            return [route.copy() for _ in range(population_size)]

        with patch(
            "route_optimizer.genetic_algorithm.generate_random_population",
            side_effect=overflowing_order,
        ) as generate_population:
            response = self.client.post("/api/v1/routes/optimize", json=self.payload)

        self.assertEqual(response.status_code, 422)
        self.assertIn("soma das demandas deve ser finita", response.json()["detail"])
        generate_population.assert_not_called()


if __name__ == "__main__":
    unittest.main()
