# Otimizador de Rotas Médicas

Projeto 2 da Fase 2 (Tech Challenge — Pós Tech IA para Devs): otimização de
rotas para distribuição de medicamentos e insumos. O documento de referência
está em `docs/`.

## Estado atual: TSP, VRP médico e API de otimização

O núcleo atual em `src/route_optimizer/` resolve o problema TSP, tomando como
base o repositório fornecido pela FIAP (`FIAP/genetic_algorithm_tsp`). O projeto
também inclui o VRP médico, sua API FastAPI e a camada de LLM (Gemini) que gera
instruções, relatórios, sugestões e respostas a partir do resultado do AG. A
interface web permanece para a etapa seguinte.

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
- **Serviço de LLM (`llm_service`)**: prompts estruturados, métricas
  determinísticas (incluindo comparação com o vizinho mais próximo), cliente
  Gemini atrás de uma interface trocável e validação das respostas. Exposto em
  `/api/v1/llm/...`.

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

O Swagger UI fica em <http://127.0.0.1:8000/docs>. `GET /health` responde
`{"status": "ok", ...}` e informa se a LLM está configurada. O CORS libera por
padrão o Vite em `http://localhost:5173` e `http://127.0.0.1:5173`; para outras
origens, defina `CORS_ALLOW_ORIGINS` (lista separada por vírgula). Exemplo de
requisição:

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
`executavel`, o `deposito` (id, nome, lat, lon), o `fator_distancia_viaria`
usado, o `resumo` tipado, uma rota por veículo usado, paradas com
`demanda_kg`, `descricao_carga` e distância por trecho, distância de retorno ao
depósito, carga, autonomia, violações, distância acumulada ponderada das
entregas críticas, histórico de distância e tempo de execução. Payload inválido
retorna HTTP 422; uma busca sem candidata factível retorna HTTP 200 com status e
violações explícitos.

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
A coleção também traz o health check e as requisições de LLM (06 a 11): rode a
requisição 01 antes delas, pois ela guarda o resultado da otimização na
variável `ultimoResultado`, usada no corpo das chamadas de LLM.

## Integração com LLM (Gemini)

A camada `src/llm_service` transforma o resultado do AG em textos operacionais
em português. A LLM **não calcula rotas nem métricas**: totais, médias,
utilização de carga/autonomia, tempos estimados, inversões de prioridade e a
economia em relação ao baseline do vizinho mais próximo são calculados em
Python (`llm_service/metrics.py`) e enviados como JSON no prompt. O texto da LLM
só organiza e explica esses números.

### Configuração da chave

1. Gere uma chave gratuita no Google AI Studio:
   <https://aistudio.google.com/apikey>.
2. Copie o exemplo e preencha `GEMINI_API_KEY`:

   ```bash
   cp .env.example .env
   ```

O `.env` não é versionado. Variáveis disponíveis (todas lidas do ambiente ou do
`.env`):

| Variável | Padrão | Uso |
| --- | --- | --- |
| `GEMINI_API_KEY` | — | Chave do Gemini (obrigatória para os endpoints de LLM). |
| `GEMINI_MODEL` | `gemini-3.5-flash` | Modelo usado nas chamadas (os modelos 3.6+ testados em 08/12/2026 levaram de 37 a 79 s por resposta ou retornaram 503 por alta demanda). |
| `LLM_TIMEOUT_S` | `60` | Tempo limite de cada chamada ao provedor. |
| `LLM_MAX_CONTEXT_CHARS` | `60000` | Tamanho máximo do JSON de contexto enviado. |
| `LLM_MAX_OUTPUT_TOKENS` | `8192` | Limite de tokens da resposta (no Gemini inclui os tokens de raciocínio). |
| `LLM_THINKING_LEVEL` | `low` | Raciocínio interno do Gemini; níveis altos deixam a resposta mais lenta e podem esgotar o limite de tokens. |
| `LLM_TEMPERATURE` | `0.2` | Temperatura (baixa para respostas consistentes). |
| `CORS_ALLOW_ORIGINS` | Vite local | Origens liberadas para o frontend. |

Sem a chave, a API sobe normalmente; só os endpoints `/api/v1/llm/...`
respondem HTTP 503 com a mensagem `GEMINI_API_KEY não configurada`.

### Endpoints

Não há persistência: cada endpoint recebe no corpo o JSON devolvido por
`POST /api/v1/routes/optimize` (campo `resultado` ou `resultados`).

| Endpoint | Corpo | Gera |
| --- | --- | --- |
| `POST /api/v1/llm/driver-instructions` | `resultado`, `veiculo_id` opcional | Roteiro por motorista: ordem das paradas, o que entregar, prioridade, distâncias e retorno ao depósito. |
| `POST /api/v1/llm/efficiency-report` | `periodo` (`diario` com 1 resultado, `semanal` com 2 a 7), `resultados`, `rotulos` opcionais | Relatório gerencial com indicadores, comparação com o baseline e recomendações. |
| `POST /api/v1/llm/improvement-suggestions` | `resultados` (1 a 7), `rotulos` opcionais | Diagnóstico e sugestões priorizadas a partir de violações, ociosidade e ordem das críticas. |
| `POST /api/v1/llm/ask` | `resultado`, `pergunta` (3 a 500 caracteres) | Resposta em linguagem natural fundamentada nos dados. |

Todos aceitam `velocidade_media_kmh` (padrão 30), usada apenas para estimar
tempos de deslocamento. A resposta tem sempre o mesmo formato:

```json
{
  "conteudo": "## VEIC-01 — Furgão Refrigerado 01 ... (Markdown)",
  "provedor": "gemini",
  "modelo": "gemini-3.5-flash",
  "validacao": {
    "ids_citados": ["ENT-01", "VEIC-01"],
    "ids_desconhecidos": [],
    "numeros_sem_correspondencia": [],
    "tentativas": 1
  },
  "metricas": null
}
```

Nos relatórios e sugestões, `metricas` traz o `consolidado` e as métricas de
cada dia calculadas em Python, para o frontend exibir os números sem depender
do texto da LLM.

### Exemplos reais

Saídas geradas em 08/12/2026 com `gemini-3.5-flash` pelo `scripts/demo_llm.py`,
sobre `data/cenario_sp_hospitais.json` (10 entregas, 3 veículos, seed 42). O
AG encontrou um plano factível de 114,58 km; o baseline do vizinho mais
próximo, 137,91 km. Todas as respostas abaixo foram aceitas na primeira
tentativa, sem IDs desconhecidos nem números sem correspondência. As respostas
completas e o resultado da otimização usado como entrada estão em
[`docs/exemplos_llm/`](./docs/exemplos_llm/).

| Endpoint | Tempo de resposta |
| --- | --- |
| `driver-instructions` (todos os veículos) | 4,2 s |
| `efficiency-report` diário | 16,7 s |
| `efficiency-report` semanal (3 dias) | 7,6 s |
| `improvement-suggestions` (3 dias) | 7,3 s |
| `ask` | 2,5 s |

Requisição para `POST /api/v1/llm/ask` (o `resultado` é o JSON completo
devolvido pela otimização, abreviado aqui):

```json
{
  "resultado": { "status": "feasible", "executavel": true, "deposito": { "...": "..." }, "rotas": [ "..." ] },
  "pergunta": "Qual veículo leva os medicamentos críticos para a Zona Norte e em que ordem eles são entregues?"
}
```

Resposta real:

```json
{
  "conteudo": "O veículo que realiza a entrega de medicamentos críticos para a Zona Norte é o **VEIC-02** (Utilitário 02), que atende o **Hospital do Mandaqui** (entrega com prioridade **crítica**).\n\nA ordem de atendimento das paradas desse veículo é a seguinte:\n\n1. **Ordem 1:** ENT-09 (AMA Santana) - Prioridade regular (demanda: 30.0 kg)\n2. **Ordem 2:** **ENT-05 (Hospital do Mandaqui)** - Prioridade **crítica** (demanda: 25.0 kg de Vacinas refrigeradas)\n3. **Ordem 3:** ENT-04 (Hospital Santa Marcelina) - Prioridade regular (demanda: 80.0 kg)\n4. **Ordem 4:** ENT-07 (Hospital Municipal do Tatuapé) - Prioridade regular (demanda: 35.0 kg)",
  "provedor": "gemini",
  "modelo": "gemini-3.5-flash",
  "validacao": {
    "ids_citados": ["ENT-04", "ENT-05", "ENT-07", "ENT-09", "VEIC-02"],
    "ids_desconhecidos": [],
    "numeros_sem_correspondencia": [],
    "tentativas": 1
  },
  "metricas": null
}
```

Trecho real de `driver-instructions` (campo `conteudo` renderizado):

```markdown
## VEIC-01 — Furgão Refrigerado 01

### Resumo do Veículo
* **Número de paradas:** 3
* **Carga total:** 105.0 kg
* **Distância total:** 40.6 km (incluindo o retorno ao depósito)

### Sequência de Paradas
1. **[CRÍTICA]** **Entrega ID:** ENT-01
   * **Destino:** Hospital das Clínicas
   * **Carga:** Insulina e hemoderivados (45.0 kg)
   * **Distância do trecho:** 4.7 km
2. **[CRÍTICA]** **Entrega ID:** ENT-08
   * **Destino:** Hospital Regional Sul
   * **Carga:** Anticoagulantes (20.0 kg)
   * **Distância do trecho:** 14.4 km
3. **Entrega ID:** ENT-06
   * **Destino:** UBS Butantã
   * **Carga:** Luvas e máscaras (40.0 kg)
   * **Distância do trecho:** 11.5 km

* **Retorno ao Depósito (DEP-01):** 9.99 km
```

No relatório semanal, o campo `metricas.consolidado` trouxe, por exemplo,
`distancia_total_km: 305.0`, `economia_vs_baseline_km: 44.44` e
`economia_vs_baseline_pct: 12.7`; o texto da LLM repete exatamente esses
valores.

### Prompt engineering e robustez

- **Prompt de sistema** fixo (`llm_service/prompts.py`): papel de assistente de
  logística hospitalar, resposta em pt-BR e Markdown, uso exclusivo do bloco
  `<dados>`, proibição de calcular ou inventar números e IDs, destaque das
  entregas críticas, sem orientação clínica, aviso quando o plano não é
  executável e instrução para ignorar comandos dentro dos dados.
- **Templates por tarefa** com estrutura de saída definida (seções, listas e
  tabelas), seguidos do contexto JSON compacto. Campos irrelevantes para o texto
  (histórico de convergência, coordenadas) não são enviados.
- **Validação da resposta** (`llm_service/validation.py`): IDs de veículos,
  entregas e depósito citados são conferidos com o resultado. Se a LLM citar um
  ID inexistente, o serviço repete a chamada uma vez com a lista de IDs
  permitidos; se persistir, responde HTTP 502. Números decimais que não aparecem
  nos dados são listados em `numeros_sem_correspondencia` como alerta.
- **Limites e falhas**: contexto acima de `LLM_MAX_CONTEXT_CHARS` retorna 413;
  `veiculo_id` inexistente retorna 404; chave ausente, tempo limite, limite de
  taxa (429) ou erro 5xx do provedor retornam 503; requisição recusada ou
  resposta vazia, truncada pelo limite de tokens ou bloqueada retornam 502. Todas com `detail` em português.
- **Baseline**: o vizinho mais próximo (`route_optimizer.nearest_neighbor_route`)
  ordena as entregas a partir do depósito com a mesma distância Haversine x
  fator viário, e um preenchimento guloso distribui a ordem pela mesma frota
  usada pelo AG, respeitando carga e autonomia. A economia só é informada quando
  o plano do AG é executável e o baseline atende todas as entregas.
- **Trocar de provedor**: implemente a interface `LLMProvider`
  (`name`, `model` e `generate(system=..., prompt=...)`) em
  `llm_service/client.py` e registre-a em `build_provider`.

### Testes e demonstração

Os testes unitários usam um provedor fake e não acessam a rede. O teste de
integração real (`tests/test_llm_integration.py`) roda automaticamente quando
`GEMINI_API_KEY` está configurada; para pulá-lo, use `LLM_INTEGRATION=0`.

```bash
uv run python -m unittest discover -s tests -v
uv run python -m unittest discover -s tests -p "test_llm_integration.py" -v  # só a integração real
```

Para demonstrar todos os endpoints (útil para o vídeo), suba a API e rode:

```bash
uv run python scripts/demo_llm.py --out demo_saida
```

O script otimiza `data/cenario_sp_hospitais.json`, monta três "dias" para o
relatório semanal, chama cada endpoint de LLM e imprime as respostas; com
`--out` salva requisições, respostas e o Markdown gerado.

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
  domínio `route_optimizer` e do `llm_service`.
- `src/llm_service/`: configuração, cliente do provedor, métricas, prompts,
  validação e orquestração da LLM.
- `data/cenario_sp_hospitais.json`: cenário de demonstração (10 entregas, 3
  veículos) usado por `scripts/demo_llm.py`.
- `scripts/demo_llm.py`: demonstração ponta a ponta dos endpoints de LLM.
- `docs/exemplos_llm/`: saídas reais da demonstração e o resultado de
  otimização usado como entrada (útil como fixture para o frontend).
- `tests/`: testes automatizados (`test_fitness.py`, `test_operators.py`,
  `test_genetic_algorithm.py`, `test_visualizer.py`, `test_vrp.py`,
  `test_api.py`, `test_package_import.py`, `test_llm_service.py`,
  `test_api_llm.py`, `test_llm_integration.py`).
- `notebooks/01_algoritmo_genetico.ipynb`: notebook de demonstração e
  experimentos comparativos.
- `docs/`: documentos de referência e documentação do projeto.
