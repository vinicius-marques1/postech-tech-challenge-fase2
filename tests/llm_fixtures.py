"""Shared fixtures for the LLM tests: a hand-built optimization result and a fake provider."""

from __future__ import annotations

import copy
from collections.abc import Callable


def sample_result() -> dict:
    """An ``OptimizeResponseSchema``-shaped result with two vehicles."""
    return copy.deepcopy(_SAMPLE)


_SAMPLE = {
    "status": "feasible",
    "executavel": True,
    "deposito": {"id": "DEP-01", "nome": "Central", "lat": -23.55, "lon": -46.63},
    "fator_distancia_viaria": 1.25,
    "resumo": {
        "distancia_total_km": 30.0,
        "veiculos_utilizados": 2,
        "total_entregas": 3,
        "entregas_atendidas": 3,
        "entregas_criticas": 1,
        "distancia_ponderada_prioridade_km": 40.0,
        "restricoes_violadas": [],
    },
    "rotas": [
        {
            "veiculo_id": "VEIC-01",
            "veiculo_nome": "Furgão 01",
            "distancia_km": 20.0,
            "distancia_retorno_km": 5.0,
            "autonomia_max_km": 80.0,
            "carga_total_kg": 60.0,
            "capacidade_max_kg": 150.0,
            "violacoes": [],
            "paradas": [
                {
                    "ordem": 1,
                    "entrega_id": "ENT-02",
                    "destino": "UBS Vila Mariana",
                    "lat": -23.58,
                    "lon": -46.63,
                    "prioridade": "regular",
                    "demanda_kg": 20.0,
                    "descricao_carga": "Seringas",
                    "distancia_trecho_km": 7.0,
                    "distancia_acumulada_km": 7.0,
                },
                {
                    "ordem": 2,
                    "entrega_id": "ENT-01",
                    "destino": "Hospital das Clínicas",
                    "lat": -23.56,
                    "lon": -46.67,
                    "prioridade": "critica",
                    "demanda_kg": 40.0,
                    "descricao_carga": "Insulina",
                    "distancia_trecho_km": 8.0,
                    "distancia_acumulada_km": 15.0,
                },
            ],
        },
        {
            "veiculo_id": "VEIC-02",
            "veiculo_nome": "Utilitário 02",
            "distancia_km": 10.0,
            "distancia_retorno_km": 5.0,
            "autonomia_max_km": 100.0,
            "carga_total_kg": 30.0,
            "capacidade_max_kg": 200.0,
            "violacoes": [],
            "paradas": [
                {
                    "ordem": 1,
                    "entrega_id": "ENT-03",
                    "destino": "Hospital Santa Marcelina",
                    "lat": -23.53,
                    "lon": -46.61,
                    "prioridade": "regular",
                    "demanda_kg": 30.0,
                    "descricao_carga": None,
                    "distancia_trecho_km": 5.0,
                    "distancia_acumulada_km": 5.0,
                }
            ],
        },
    ],
    "historico_distancia_km": [40.0, 30.0],
    "geracoes_executadas": 10,
    "tempo_execucao_ms": 12.5,
}


class FakeProvider:
    """Records prompts and returns scripted answers (str or exception)."""

    name = "fake"
    model = "fake-model"

    def __init__(self, *answers: str | Exception | Callable[[str], str]) -> None:
        self.answers = list(answers) or ["Resposta sobre VEIC-01."]
        self.calls: list[dict[str, str]] = []

    def generate(self, *, system: str, prompt: str) -> str:
        self.calls.append({"system": system, "prompt": prompt})
        answer = self.answers[min(len(self.calls), len(self.answers)) - 1]
        if isinstance(answer, Exception):
            raise answer
        if callable(answer):
            return answer(prompt)
        return answer
