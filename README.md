# Otimizador de Rotas Médicas

Projeto 2 da Fase 2 (Tech Challenge — Pós Tech IA para Devs): otimização de
rotas para distribuição de medicamentos e insumos. O documento de referência
está em `docs/`.

## Estado atual: TSP, VRP médico e API de otimização

O núcleo atual em `src/route_optimizer/` resolve o problema TSP, tomando como
base o repositório fornecido pela FIAP (`FIAP/genetic_algorithm_tsp`). O projeto
também inclui o VRP médico e sua API FastAPI. A integração com LLM e a interface
web permanecem para etapas seguintes.

- **Representação genética (`models.py`)**: rotas como permutações válidas de
  coordenadas `(x, y)` ou de objetos `DeliveryPoint`, com suporte a ponto de
  partida fixo (`fixed_start=True`, ex.: Hospital Universitário como depósito).
- **Função fitness e distâncias (`fitness.py`)**: minimização da distância total
  da rota fechada via `fitness = 1 / (distância + ε)`, com suporte a distância
  Euclidiana e geodésica de Haversine (em km).
- **Operadores genéticos (`operators.py`)**:
  - **Seleção**: Torneio (`tournament`), Roleta proporcional ao fitness
    (`roulette`) e Top-K (`top_k`).
  - **Crossover**: *Order Crossover* (`ox`, aprimorado a partir do código-base
    da FIAP) e *Partially Mapped Crossover* (`pmx`).
  - **Mutação**: Inversão de segmento (`inversion`, atendendo ao aprimoramento
    previsto no código-base da FIAP), Troca aleatória (`swap`) e Troca
    adjacente (`adjacent_swap`).
  - **Elitismo**: preservação configurável dos melhores indivíduos a cada
    geração.
- **Motor evolutivo (`genetic_algorithm.py`)**: classe
  `GeneticAlgorithmTSP` (e helper `optimize_route`) com cache de matriz de
  distâncias, parada antecipada por estagnação, semente reprodutível, heurística
  baseline `nearest_neighbor_route` e ganchos `fitness_fn`, `route_evaluator` e
  `route_decoder`, reutilizados pelo otimizador VRP.
- **Benchmarks (`benchmarks.py`)**: instâncias padrão da FIAP (5, 10, 12 e 15
  cidades), benchmark `ATT48` com ótimo conhecido e amostra realista de entregas
  médicas em São Paulo (`MEDICAL_ROUTES_SAMPLE`).
- **Visualização interativa em Pygame (`visualizer.py`)**: baseada no modelo
  visual da FIAP (`tsp.py`), com mapa de rotas, curva de convergência e métricas
  em dois modos:
  - **`live` (tempo real)**: mostra geração a geração a melhor rota (azul),
    rotas candidatas sendo testadas (cinza) e o gráfico de convergência ao vivo.
  - **`final` (resultado final)**: executa a otimização primeiro e abre a janela
    já com a rota final otimizada e a curva completa de convergência.
- **VRP (`vrp.py`, `vrp_models.py`, `geo.py`)**: atribui cada entrega uma vez a
  rotas de múltiplos veículos, considerando prioridade, capacidade e autonomia.
  Cada rota parte e retorna ao depósito; uma candidata com violações é marcada
  como não executável.
- **API FastAPI (`medical_routes_api`)**: `POST /api/v1/routes/optimize` aceita
  cenários tipados e devolve rotas, métricas e violações. O processamento da
  API é headless; o visualizador Pygame permanece um utilitário local.

As coordenadas em `MEDICAL_ROUTES_SAMPLE` são uma amostra de demonstração em
São Paulo. O repositório não registra fonte de verificação da precisão dos
endereços.

## Distâncias e restrições do VRP

- As distâncias usam Haversine em km, multiplicada por um fator viário
  configurável (padrão `1.25`). É uma estimativa em linha reta corrigida, não
  uma rota real pelas ruas.
- A distância de retorno ao depósito é contabilizada na distância total e na
  autonomia.
- O objetivo inclui a distância acumulada até entregas críticas, com peso 5.
  Entregas regulares não recebem custo de urgência; sua ordem é avaliada pela
  distância total. A preferência por críticas é suave e não garante que toda
  crítica preceda toda regular.
- O solver não penaliza o uso de veículos adicionais com um custo arbitrário.
  Para uma mesma ordem de entregas, se partições tiverem o mesmo custo de
  distância e urgência crítica, prefere a que usa menos veículos.
- Capacidade e autonomia são restrições rígidas para uma rota executável. Se a
  busca não encontrar uma rota factível, a API retorna
  `no_feasible_solution_found`, com uma candidata diagnóstica e suas violações.
  Isso não é uma prova matemática de inviabilidade.
- A soma exata das demandas de todas as entregas precisa caber no maior float
  finito. A validação não depende da ordem de entrada, e as cargas por rota usam
  soma compensada; agregados que excedem o limite são rejeitados como entrada
  inválida.
- Para cada ordem de entregas, o decodificador procura primeiro uma partição
  factível entre os veículos. Entre partições factíveis, minimiza a soma da
  distância ponderada pela prioridade com a distância total; somente quando não
  existe partição factível para aquela ordem escolhe a melhor candidata
  diagnóstica. Partições repetidas são reutilizadas em cache limitado por
  requisição.

## API FastAPI

Instale as dependências opcionais da API antes de iniciar o servidor:

```bash
uv sync --locked --extra api
```

Inicie o servidor local com:

```bash
uv run uvicorn medical_routes_api.main:app --reload
```

O Swagger UI fica em <http://127.0.0.1:8000/docs>. Exemplo de requisição:

```json
{
  "deposito": {"id": "DEP-01", "nome": "Central", "lat": -23.5665, "lon": -46.7406},
  "veiculos": [
    {"id": "VEIC-01", "nome": "Furgão 01", "capacidade_max_kg": 150, "autonomia_max_km": 80}
  ],
  "entregas": [
    {
      "id": "ENT-01", "destino": "Hospital das Clínicas",
      "lat": -23.5576, "lon": -46.6694, "demanda_kg": 45,
      "prioridade": "critica", "descricao_carga": "Medicamentos críticos"
    },
    {
      "id": "ENT-02", "destino": "UBS Butantã",
      "lat": -23.5718, "lon": -46.7082, "demanda_kg": 30,
      "prioridade": "regular"
    }
  ],
  "fator_distancia_viaria": 1.25,
  "parametros_ag": {
    "tamanho_populacao": 100, "geracoes": 200,
    "taxa_mutacao": 0.25, "taxa_crossover": 0.9,
    "elitismo": 2, "seed": 42
  }
}
```

As prioridades aceitas são `critica` e `regular`. A resposta contém `status`,
`executavel`, resumo, uma rota por veículo usado, paradas com distância por
trecho, distância de retorno ao depósito, carga, autonomia, violações, distância
acumulada ponderada das entregas críticas, histórico de distância e tempo de
execução. Payload inválido retorna HTTP 422; uma busca sem candidata factível
retorna HTTP 200 com status e violações explícitos.

Como o endpoint é síncrono, a API limita cada cenário a 30 entregas e 10
veículos, população máxima de 100 indivíduos, 200 gerações e fator viário de
até 3.0. Esses limites restringem o trabalho por requisição, mas não garantem
uma latência fixa; ajuste população e gerações conforme o orçamento de resposta
do ambiente de execução.

### Testes no Postman

Importe [`docs/postman_collection.json`](./docs/postman_collection.json) no
Postman. Inicie a API conforme as instruções acima; se necessário, altere a
variável `baseUrl` da coleção. As requisições incluem um cenário factível, o
limite de 30 entregas e 10 veículos, um cenário não factível e uma entrada
inválida. A requisição de limite gera os dados sintéticos automaticamente e
usa parâmetros do AG reduzidos para manter a execução do teste manual rápida.
Os scripts da coleção validam os status e campos relevantes das respostas.

## Uso rápido e visualização Pygame

A otimização e a visualização são configuradas diretamente pelo `GAConfig`,
usando `visualization="none"` (padrão, apenas terminal), `"live"` (ao vivo) ou
`"final"` (resultado final):

```python
from route_optimizer import GAConfig, MEDICAL_ROUTES_SAMPLE, optimize_route

config = GAConfig(
    population_size=100,
    generations=200,
    mutation_rate=0.25,
    elitism_size=2,
    selection_method="tournament",
    crossover_method="ox",
    mutation_method="inversion",
    distance_metric="haversine",
    fixed_start=True,
    visualization="live",  # "none", "live" (ao vivo) ou "final" (resultado final)
    visualization_fps=20,
    seed=42,
)

resultado = optimize_route(MEDICAL_ROUTES_SAMPLE, config=config)
print(f"Distância otimizada: {resultado.best_distance:.2f} km")
print(f"Melhoria vs melhor inicial: {resultado.improvement_pct:.1f}%")
```

Para rodar o TSP direto sem escrever código, ajuste as constantes no topo de
`main.py` e execute `uv run python main.py`.

Atalhos de teclado na janela Pygame:
- `ESPAÇO`: pausar / continuar evolução (modo `live`)
- `+` / `-` (ou `↑` / `↓`): aumentar / diminuir velocidade (FPS no modo `live`)
- `R`: reiniciar evolução (modo `live`)
- `N`: mostrar / ocultar a rota baseline Vizinho Mais Próximo
- `Q` ou `ESC`: fechar a janela

Opcionalmente, também é possível executar via linha de comando:

```bash
uv run python -m route_optimizer.visualizer --mode live --dataset medical
uv run python -m route_optimizer.visualizer --mode final --dataset medical
```

## Compatibilidade e extensão do TSP

O solver TSP continua disponível sem alterar seu contrato. O VRP reutiliza os
ganchos de avaliação e decodificação de rotas:

- **`route_evaluator(route) -> (custo_total, fitness)`**: substitui a avaliação
  de circuito único e mantém `best_distance` e a curva de convergência alinhados
  ao custo real.
- **`route_decoder(route) -> list[list[Point]]`**: permite ao visualizador
  Pygame desenhar automaticamente uma cor diferente para cada veículo no mapa.

## Ambiente de desenvolvimento

Instale o `uv` seguindo as instruções oficiais para seu sistema operacional:
<https://docs.astral.sh/uv/getting-started/installation/>.

Na raiz do repositório, sincronize o ambiente de desenvolvimento, incluindo a
API (extra `api`), e as dependências registradas:

```bash
uv sync --locked --extra api
```

O `uv` cria o ambiente local em `.venv/`, que não deve ser compartilhado nem
versionado. Use `uv run` para executar comandos nele:

```bash
uv run python --version
uv run python -m unittest discover -s tests -v
```

Para instalar somente as dependências de runtime do domínio (sem as
dependências HTTP e de desenvolvimento), use `uv sync --locked --no-dev`.
Em deploy do serviço HTTP, instale o extra da API sem as dependências de
desenvolvimento com `uv sync --locked --no-dev --extra api`.

Quando o `pyproject.toml` mudar, atualize e versione também o lockfile:

```bash
uv lock
```

## Estrutura

- `main.py`: arquivo principal para execução direta (configure dataset, operadores e visualização `"live"`/`"final"`/`"none"` no topo do arquivo).
- `src/route_optimizer/`: pacote de domínio com TSP, VRP, cálculo geográfico,
  benchmarks offline e visualizador local.
- `src/medical_routes_api/`: aplicação FastAPI e schemas HTTP, dependente do
  domínio `route_optimizer`.
- `tests/`: testes automatizados (`test_fitness.py`, `test_operators.py`,
  `test_genetic_algorithm.py`, `test_visualizer.py`, `test_vrp.py`,
  `test_api.py`, `test_package_import.py`).
- `notebooks/01_algoritmo_genetico.ipynb`: notebook de demonstração e
  experimentos comparativos.
- `docs/`: documentos de referência e documentação do projeto.
