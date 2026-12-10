"""End-to-end demo of the LLM endpoints against a running API.

Usage (with the API running on port 8000 and GEMINI_API_KEY in .env):

    uv run python scripts/demo_llm.py
    uv run python scripts/demo_llm.py --base-url http://127.0.0.1:8000 --out demo_saida

It optimizes ``data/cenario_sp_hospitais.json``, then calls every
``/api/v1/llm/...`` endpoint and prints the Markdown answers. For the weekly
report it builds three "days" from subsets of the same scenario. With
``--out`` each request and response is saved as JSON plus the answer as .md.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCENARIO = ROOT / "data" / "cenario_sp_hospitais.json"


def post(base_url: str, path: str, payload: dict, timeout: float = 120.0) -> dict:
    request = urllib.request.Request(
        base_url.rstrip("/") + path,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = json.load(response)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")
        sys.exit(f"{path} -> HTTP {exc.code}: {detail}")
    print(f"  {path} respondeu em {time.perf_counter() - started:.1f} s")
    return body


def day_scenario(base: dict, delivery_ids: list[str], seed: int) -> dict:
    scenario = copy.deepcopy(base)
    scenario["entregas"] = [e for e in base["entregas"] if e["id"] in delivery_ids]
    scenario["parametros_ag"]["seed"] = seed
    return scenario


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--out", type=Path, help="Diretório para salvar as saídas.")
    args = parser.parse_args()

    scenario = json.loads(SCENARIO.read_text(encoding="utf-8"))
    print("1) Otimizando o cenário com o algoritmo genético...")
    result = post(args.base_url, "/api/v1/routes/optimize", scenario)
    print(
        f"  status={result['status']} distância={result['resumo']['distancia_total_km']:.2f} km"
        f" veículos={result['resumo']['veiculos_utilizados']}"
    )

    ids = [e["id"] for e in scenario["entregas"]]
    days = [
        result,
        post(args.base_url, "/api/v1/routes/optimize", day_scenario(scenario, ids[:7], 7)),
        post(args.base_url, "/api/v1/routes/optimize", day_scenario(scenario, ids[3:], 11)),
    ]
    first_vehicle = result["rotas"][0]["veiculo_id"]

    calls = {
        "instrucoes_motorista": (
            "/api/v1/llm/driver-instructions",
            {"resultado": result, "veiculo_id": first_vehicle},
        ),
        "relatorio_diario": ("/api/v1/llm/efficiency-report", {"resultados": [result]}),
        "relatorio_semanal": (
            "/api/v1/llm/efficiency-report",
            {"periodo": "semanal", "resultados": days, "rotulos": ["Seg", "Ter", "Qua"]},
        ),
        "sugestoes_melhoria": (
            "/api/v1/llm/improvement-suggestions",
            {"resultados": days, "rotulos": ["Seg", "Ter", "Qua"]},
        ),
        "pergunta": (
            "/api/v1/llm/ask",
            {
                "resultado": result,
                "pergunta": "Qual veículo leva os medicamentos críticos para a Zona Norte "
                "e em que ordem eles são entregues?",
            },
        ),
    }
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "otimizacao.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    for step, (name, (path, payload)) in enumerate(calls.items(), start=2):
        print(f"\n{step}) {name}")
        body = post(args.base_url, path, payload)
        validation = body["validacao"]
        print(
            f"  modelo={body['modelo']} tentativas={validation['tentativas']} "
            f"ids_desconhecidos={validation['ids_desconhecidos']} "
            f"numeros_sem_correspondencia={validation['numeros_sem_correspondencia']}"
        )
        print("-" * 72)
        print(body["conteudo"])
        print("-" * 72)
        if args.out:
            (args.out / f"{name}.json").write_text(
                json.dumps({"requisicao": payload, "resposta": body}, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            (args.out / f"{name}.md").write_text(body["conteudo"], encoding="utf-8")


if __name__ == "__main__":
    main()
