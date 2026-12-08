import unittest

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


if __name__ == "__main__":
    unittest.main()
