import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from llm_fixtures import FakeProvider, sample_result
from llm_service import LLMService, LLMSettings, LLMUnavailableError
from llm_service import LLMProviderError
from medical_routes_api.llm_routes import build_llm_service, get_llm_service
from medical_routes_api.main import app


class LLMApiTest(unittest.TestCase):
    def setUp(self):
        self.provider = FakeProvider("## VEIC-01 — Furgão 01\n1. ENT-02, 7,0 km")
        app.dependency_overrides[get_llm_service] = lambda: LLMService(self.provider)
        self.client = TestClient(app)
        self.result = sample_result()

    def tearDown(self):
        app.dependency_overrides.clear()

    def test_driver_instructions(self):
        response = self.client.post(
            "/api/v1/llm/driver-instructions",
            json={"resultado": self.result, "veiculo_id": "VEIC-01"},
        )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertIn("VEIC-01", body["conteudo"])
        self.assertEqual(body["provedor"], "fake")
        self.assertEqual(body["validacao"]["ids_desconhecidos"], [])
        self.assertEqual(body["validacao"]["tentativas"], 1)
        self.assertIsNone(body["metricas"])

    def test_unknown_vehicle_returns_404(self):
        response = self.client.post(
            "/api/v1/llm/driver-instructions",
            json={"resultado": self.result, "veiculo_id": "VEIC-99"},
        )
        self.assertEqual(response.status_code, 404)

    def test_daily_and_weekly_reports_return_metrics(self):
        daily = self.client.post(
            "/api/v1/llm/efficiency-report", json={"resultados": [self.result]}
        )
        weekly = self.client.post(
            "/api/v1/llm/efficiency-report",
            json={
                "periodo": "semanal",
                "resultados": [self.result, self.result],
                "rotulos": ["08/12", "09/12"],
            },
        )

        self.assertEqual(daily.status_code, 200)
        self.assertEqual(daily.json()["metricas"]["consolidado"]["dias"], 1)
        self.assertEqual(weekly.status_code, 200)
        consolidated = weekly.json()["metricas"]["consolidado"]
        self.assertEqual(consolidated["distancia_total_km"], 60.0)
        self.assertEqual(weekly.json()["metricas"]["dias"][1]["rotulo"], "09/12")

    def test_report_period_validation(self):
        for payload in (
            {"periodo": "diario", "resultados": [self.result, self.result]},
            {"periodo": "semanal", "resultados": [self.result]},
            {"resultados": [self.result] * 8, "periodo": "semanal"},
            {"resultados": [self.result], "rotulos": ["a", "b"]},
        ):
            with self.subTest(payload=list(payload)):
                response = self.client.post("/api/v1/llm/efficiency-report", json=payload)
                self.assertEqual(response.status_code, 422)

    def test_improvement_suggestions_and_question(self):
        suggestions = self.client.post(
            "/api/v1/llm/improvement-suggestions", json={"resultados": [self.result]}
        )
        answer = self.client.post(
            "/api/v1/llm/ask",
            json={"resultado": self.result, "pergunta": "Quem leva a insulina?"},
        )

        self.assertEqual(suggestions.status_code, 200)
        self.assertIn("indicadores_melhoria", suggestions.json()["metricas"]["dias"][0])
        self.assertEqual(answer.status_code, 200)
        self.assertIn("Quem leva a insulina?", self.provider.calls[-1]["prompt"])

    def test_question_is_validated(self):
        response = self.client.post(
            "/api/v1/llm/ask", json={"resultado": self.result, "pergunta": "x" * 501}
        )
        self.assertEqual(response.status_code, 422)

    def test_provider_failures_map_to_502_and_503(self):
        cases = [
            (LLMUnavailableError("Tempo limite excedido"), 503),
            (LLMProviderError("recusou"), 502),
            ("VEIC-77 leva tudo.", 502),
        ]
        for outcome, status in cases:
            with self.subTest(status=status):
                self.provider.answers = [outcome]
                self.provider.calls.clear()
                response = self.client.post(
                    "/api/v1/llm/ask",
                    json={"resultado": self.result, "pergunta": "Resumo do dia?"},
                )
                self.assertEqual(response.status_code, status)
                self.assertTrue(response.json()["detail"])

    def test_context_too_large_returns_413(self):
        app.dependency_overrides[get_llm_service] = lambda: LLMService(
            self.provider, max_context_chars=100
        )
        response = self.client.post(
            "/api/v1/llm/ask", json={"resultado": self.result, "pergunta": "Resumo?"}
        )
        self.assertEqual(response.status_code, 413)

    def test_results_over_optimization_limits_are_rejected(self):
        many_stops = dict(self.result)
        stop = self.result["rotas"][0]["paradas"][0]
        many_stops["rotas"] = [
            {**self.result["rotas"][0], "paradas": [dict(stop, ordem=i) for i in range(31)]}
        ]
        many_vehicles = dict(self.result)
        many_vehicles["rotas"] = [dict(self.result["rotas"][1]) for _ in range(11)]

        for result in (many_stops, many_vehicles):
            response = self.client.post(
                "/api/v1/llm/ask", json={"resultado": result, "pergunta": "Resumo?"}
            )
            self.assertEqual(response.status_code, 422)
        self.assertEqual(self.provider.calls, [])

    def test_missing_api_key_returns_503(self):
        app.dependency_overrides.clear()
        build_llm_service.cache_clear()
        with patch(
            "medical_routes_api.llm_routes.settings_from_env",
            return_value=LLMSettings(api_key=None),
        ):
            response = self.client.post(
                "/api/v1/llm/ask", json={"resultado": self.result, "pergunta": "Resumo?"}
            )
        build_llm_service.cache_clear()
        self.assertEqual(response.status_code, 503)
        self.assertIn("GEMINI_API_KEY", response.json()["detail"])


class HealthAndCorsTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_health(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["status"], "ok")
        self.assertIn("llm_configurado", body)
        self.assertEqual(body["llm_provedor"], "gemini")

    def test_cors_allows_vite_dev_server(self):
        response = self.client.options(
            "/api/v1/routes/optimize",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "POST",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.headers["access-control-allow-origin"], "http://localhost:5173"
        )

    def test_cors_origins_from_env(self):
        from medical_routes_api.main import cors_origins_from_env

        with patch.dict("os.environ", {"CORS_ALLOW_ORIGINS": "https://a.com, https://b.com"}):
            self.assertEqual(cors_origins_from_env(), ["https://a.com", "https://b.com"])

    def test_cors_origins_are_read_from_dotenv(self):
        from medical_routes_api import main

        with patch.dict("os.environ", {}, clear=True), patch.object(
            main,
            "load_dotenv_if_available",
            side_effect=lambda: __import__("os").environ.update(
                CORS_ALLOW_ORIGINS="https://front.example"
            ),
        ):
            self.assertEqual(main.cors_origins_from_env(), ["https://front.example"])


if __name__ == "__main__":
    unittest.main()
