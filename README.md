# Otimizador de Rotas Médicas

Projeto 2 da Fase 2 (Tech Challenge — Pós Tech IA para Devs): otimização de
rotas para distribuição de medicamentos e insumos. O documento de referência
está em `docs/`.

## Estado atual: etapa 1 concluída — Algoritmo Genético (TSP)

O núcleo atual em `src/route_optimizer/` resolve o problema TSP, tomando como
base o repositório fornecido pela FIAP (`FIAP/genetic_algorithm_tsp`). A etapa 1
está concluída. O projeto ainda não implementa as restrições logísticas de VRP,
a API FastAPI, a integração com LLM nem a interface web.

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
- **Motor evolutivo e extensibilidade (`genetic_algorithm.py`)**: classe
  `GeneticAlgorithmTSP` (e helper `optimize_route`) com cache de matriz de
  distâncias, parada antecipada por estagnação, semente reprodutível, heurística
  baseline `nearest_neighbor_route` e ganchos `fitness_fn`, `route_evaluator` e
  `route_decoder` preparados para a incorporação futura de restrições
  (prioridades, capacidade, autonomia e múltiplos veículos / VRP).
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

## Próxima etapa: Pessoa 2 — Restrições Logísticas e API

O próximo passo é evoluir o TSP atual para um problema de roteamento com
múltiplos veículos (VRP) e expor a otimização por uma API FastAPI. O escopo
previsto é:

- Modelar entregas, depósito e veículos, incluindo prioridade, demanda,
  capacidade de carga e autonomia.
- Definir como as entregas são distribuídas entre veículos e como a função
  fitness trata distância, prioridades e restrições, distinguindo soluções
  viáveis de cenários sem solução viável.
- Calcular distâncias geográficas com coordenadas reais e pré-calcular a matriz
  usada durante a otimização.
- Manter o núcleo executável sem interface gráfica e criar endpoints FastAPI
  com schemas Pydantic e um contrato JSON estável para a Pessoa 3 (LLM) e a
  Pessoa 4 (frontend).
- Adicionar testes para as restrições e para os endpoints, além de documentar a
  API.

Como primeiro marco de integração, validar um cenário com mais de um veículo,
garantindo que cada entrega seja atribuída uma única vez e que as distâncias e
restrições reportadas correspondam às rotas retornadas.

## Uso rápido e visualização no mapa (Pygame)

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

Para rodar direto sem escrever código, ajuste as constantes no topo de `main.py`
e execute `.venv\Scripts\python.exe main.py`.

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

## Ganchos existentes para a evolução a VRP

O código oferece pontos de extensão que podem ser usados na etapa da Pessoa 2,
mas eles **não implementam por si só** prioridades, capacidade, autonomia ou
distribuição de entregas entre veículos:

- **`DeliveryPoint`**: como é `@dataclass(frozen=True)`, pode ser estendido por
  herança para adicionar campos de domínio (ex.: prioridade e demanda).
- **`calculate_multi_route_distance(routes, distance_fn)`**: soma a distância de
  múltiplas sub-rotas.
- **`route_evaluator(route) -> (custo_total, fitness)`**: substitui a avaliação
  de circuito único e mantém `best_distance` e a curva de convergência alinhados
  ao custo real (distância de vários veículos + penalidades).
- **`route_decoder(route) -> list[list[Point]]`**: permite ao visualizador
  Pygame desenhar automaticamente uma cor diferente para cada veículo no mapa.

## Ambiente de desenvolvimento

Instale o `uv` seguindo as instruções oficiais para seu sistema operacional:
<https://docs.astral.sh/uv/getting-started/installation/>.

Na raiz do repositório, sincronize o ambiente e as dependências registradas:

```bash
uv sync --locked
```

O `uv` cria o ambiente local em `.venv/`, que não deve ser compartilhado nem
versionado. Use `uv run` para executar comandos nele:

```bash
uv run python --version
uv run python -m unittest discover -s tests -v
```

Quando o `pyproject.toml` mudar, atualize e versione também o lockfile:

```bash
uv lock
```

## Estrutura

- `main.py`: arquivo principal para execução direta (configure dataset, operadores e visualização `"live"`/`"final"`/`"none"` no topo do arquivo).
- `src/route_optimizer/`: pacote principal Python (`models.py`, `fitness.py`,
  `operators.py`, `genetic_algorithm.py`, `benchmarks.py`, `visualizer.py`).
- `tests/`: testes automatizados (`test_fitness.py`, `test_operators.py`,
  `test_genetic_algorithm.py`, `test_visualizer.py`, `test_package_import.py`).
- `notebooks/01_algoritmo_genetico.ipynb`: notebook de demonstração e
  experimentos comparativos.
- `docs/`: documentos de referência e documentação do projeto.
