# Documento de Arquitetura da Solução — Otimização de Rotas Médicas (Tech Challenge Fase 2)

Este guia define a arquitetura técnica, os contratos de dados, a organização de pastas e as responsabilidades de integração entre as camadas do **Projeto 2: Otimização de Rotas para Distribuição de Medicamentos e Insumos**. Ele foi estruturado para que cada desenvolvedor saiba exatamente onde atuar sem quebrar o trabalho das etapas anteriores ou seguintes.

---

## 1. Visão Geral e Princípios Arquiteturais

O sistema resolve o problema de roteamento de veículos com restrições (VRP) aplicado à logística hospitalar, combinando um **motor evolutivo (Algoritmo Genético)** em Python com **camadas de IA Generativa (LLM)** e uma **interface web interativa**.

### Decisões-Chave de Arquitetura

- **Separação entre domínio e transporte:** O pacote `src/route_optimizer` contém o AG, VRP e geografia sem depender de FastAPI. A aplicação HTTP e seus schemas Pydantic ficam em `src/medical_routes_api` e chamam o domínio; o visualizador `pygame` permanece como utilitário local.
- **Dependências opcionais da API:** FastAPI, Pydantic e Uvicorn pertencem ao extra `api` do `pyproject.toml`. O domínio pode ser instalado sem essas dependências; para executar a aplicação HTTP, instalar com `uv sync --extra api`.
- **Cálculo Geográfico Offline e Determinístico:** As coordenadas de entrada são latitudes e longitudes reais (`lat`, `lon`). As distâncias entre pontos são calculadas localmente em quilômetros via fórmula de _Haversine_ (com fator de correção viária configurável, ex.: `1.25x`), garantindo execução rápida das gerações do AG e reprodutibilidade nos testes automatizados e _benchmarks_.
- **Contratos Tipados via Pydantic:** Toda comunicação entre o motor AG, o serviço de LLM e o frontend ReactJS passa por schemas Pydantic no FastAPI, evitando acoplamento implícito.
- **Contexto Estruturado para LLM (Anti-Alucinação):** A LLM não calcula rotas nem inventa métricas. Ela recebe um JSON consolidado com os resultados matemáticos da otimização (rotas, distâncias, prioridades atendidas, carga e autonomia) para gerar instruções aos motoristas, relatórios de eficiência, sugestões operacionais e respostas em linguagem natural.

---

## 2. Diagrama de Arquitetura da Solução

```mermaid
flowchart TB
    subgraph Client["Camada de Apresentação & Análise"]
        ReactApp["Frontend Web (ReactJS + Vite)\n• Cadastro/Seleção de Cenário\n• Mapa Interativo (React-Leaflet)\n• Painel de Frota & Restrições\n• Relatórios, Instruções & Chat LLM"]
        Scripts["Scripts / Notebooks / CLI\n• Execução de Benchmarks\n• Visualizador Pygame (Legado/Debug)"]
    end

    subgraph Backend["Backend Python (FastAPI)"]
        direction TB
        APIGateway["Aplicação HTTP (src/medical_routes_api)\nFastAPI + Pydantic\n• GET /health\n• POST /api/v1/routes/optimize\n• POST /api/v1/llm/driver-instructions\n• POST /api/v1/llm/efficiency-report\n• POST /api/v1/llm/improvement-suggestions\n• POST /api/v1/llm/ask"]

        subgraph CoreDomain["Núcleo de Domínio & Otimização (src/route_optimizer)"]
            GeoEngine["Módulo Geográfico\n• Validação Lat/Lon\n• Matriz de Distâncias (Haversine km)"]
            GAEngine["Motor Algoritmo Genético (VRP)\n• Codificação Multi-Veículo\n• Seleção, Crossover & Mutação\n• Fitness + Penalização de Restrições\n  (Prioridade, Carga, Autonomia)"]
            BenchEngine["Motor de Benchmark Offline\n• Heurística Construtiva (Vizinho Mais Próximo)\n• Busca Local (2-opt)\n• Executado por scripts/notebooks"]
        end

        LLMOrchestrator["Orquestrador LLM (src/llm_service)\n• Métricas Determinísticas + Baseline\n• Prompt Templates Estruturados\n• Injeção de Contexto JSON da Rota\n• Validação de IDs & Tratamento de Erros"]
    end

    subgraph External["Serviços Externos"]
        OSMTiles["OpenStreetMap Tiles\n(Camada Visual do Mapa)"]
        LLMProvider["Provedor de LLM Pré-Treinada\n(Google Gemini, trocável)"]
    end

    ReactApp <-->|"HTTP / JSON"| APIGateway
    ReactApp -->|"Carrega Mapa Base"| OSMTiles
    Scripts --> GAEngine
    Scripts --> BenchEngine

    APIGateway --> GAEngine
    APIGateway --> LLMOrchestrator

    GAEngine <--> GeoEngine
    BenchEngine <--> GeoEngine
    LLMOrchestrator <-->|"Prompts + Dados Consolidados"| LLMProvider

```

---

## 3. Detalhamento dos Componentes e Fluxo de Dados

### 3.1. Núcleo de Otimização (`src/route_optimizer`) — Pessoas 1 e 2

Responsável por estender o TSP para VRP médico:

1. **Entrada:** Lista de pontos de entrega (com `id`, `nome`, `lat`, `lon`, `demanda_kg`, `prioridade`), ponto de origem (depósito/hospital central) e lista de veículos disponíveis (com `id`, `capacidade_max_kg`, `autonomia_max_km`).
2. **Matriz de Distâncias:** Pré-calculada uma única vez antes do loop evolutivo. Haversine multiplicada pelo fator viário configurado é uma estimativa, não uma distância real por ruas.
3. **Modelagem das Restrições no AG:**

- **Múltiplos veículos:** O cromossomo mantém uma permutação de todas as entregas; um decodificador divide essa ordem em segmentos atribuídos à frota, evitando delimitadores incompatíveis com os operadores de permutação atuais.
- **Prioridades de entrega:** O objetivo soma a distância acumulada até entregas críticas com peso 5. Entregas regulares não recebem custo de urgência e são consideradas pelo custo de distância total. A preferência por críticas é suave, sem garantir precedência absoluta sobre todas as regulares.

- **Capacidade de carga e autonomia:** São restrições para uma rota executável. Autonomia e distância incluem o retorno ao depósito. Se a busca não encontra rota factível, o resultado apresenta uma candidata diagnóstica e as violações, sem alegar prova matemática de inviabilidade.
- **Demanda total:** Além de validar cada demanda individual, o núcleo soma os
  valores exatamente para rejeitar totais acima do maior float finito, sem
  depender da ordem das entregas. Cargas de segmentos e rotas usam soma
  compensada para evitar overflow causado por arredondamento durante a
  acumulação.

Para cada ordem de entregas, o decodificador primeiro procura uma divisão
factível entre os veículos. Havendo uma, escolhe a divisão que minimiza a soma
da distância ponderada pela prioridade com a distância total, alinhando o
objetivo da divisão ao fitness do AG. Em empate nesse custo para uma mesma ordem,
prefere a divisão que usa menos veículos, sem atribuir um custo operacional
arbitrário à frota. Uma candidata não factível nunca supera uma factível; se
nenhuma divisão for factível, o solver retorna uma candidata diagnóstica. As
métricas de trechos são calculadas uma vez por ordem e partições repetidas são
reutilizadas por um cache LRU limitado por requisição.

4. **Saída:** Resultado estruturado com status de factibilidade, rotas por veículo, distância por trecho e retorno, carga transportada, violações, distância acumulada ponderada das entregas críticas e histórico de distância.

### 3.2. Aplicação HTTP (`src/medical_routes_api`) — Pessoas 2 e 3

Exposta via **FastAPI** com documentação automática em `/docs` (Swagger UI) e `/redoc`:

Este pacote é a composição da aplicação e da camada de transporte; ele importa
`route_optimizer` e, na etapa da Pessoa 3, integrará também o serviço LLM. O
domínio não importa nem depende desta aplicação.

Instalação local da aplicação: `uv sync --locked --extra api`. Em produção,
`uv sync --locked --no-dev --extra api`.

- `POST /api/v1/routes/optimize`: Recebe o cenário logístico e parâmetros opcionais do AG (`tamanho_populacao`, `geracoes`, `taxa_mutacao`, `taxa_crossover`, `elitismo` e `seed`) dentro de `parametros_ag`, executa o otimizador e devolve o plano de rotas completo.

Os comparativos de desempenho são executados offline por scripts/notebooks na
etapa da Pessoa 5. A API não expõe endpoint de benchmark; o motor comparativo
permanece separado do gateway HTTP.

A API limita cada cenário a 30 entregas, 10 veículos, população de até 100
indivíduos e 200 gerações. Esses limites controlam o tamanho máximo do trabalho,
mas não asseguram latência fixa; por ser síncrono, o endpoint deve ser
configurado com população e gerações compatíveis com o orçamento de resposta do
ambiente.

- `GET /health`: verificação de disponibilidade; informa também se a LLM está configurada.

- CORS configurável por `CORS_ALLOW_ORIGINS` (padrão: Vite em `localhost:5173`).

Os endpoints de LLM não têm persistência: recebem no corpo o JSON devolvido por `/api/v1/routes/optimize`.

- `POST /api/v1/llm/driver-instructions`: Recebe o resultado de uma otimização (e opcionalmente `veiculo_id`) e gera um roteiro passo a passo em linguagem clara para cada motorista.

- `POST /api/v1/llm/efficiency-report`: Gera um relatório gerencial diário (1 resultado) ou semanal (2 a 7 resultados) destacando distância, tempo estimado, utilização da frota e economia em relação ao baseline do vizinho mais próximo.

- `POST /api/v1/llm/improvement-suggestions`: Gera sugestões de melhoria logística a partir de violações, carga/autonomia ociosa e ordem das entregas críticas.

- `POST /api/v1/llm/ask`: Recebe o JSON da solução atual + uma pergunta livre do usuário (ex.: _"Qual veículo leva os medicamentos críticos para a Zona Norte?"_) e retorna a resposta fundamentada nos dados.

Todas as respostas de LLM seguem o mesmo schema: `conteudo` (Markdown pt-BR), `provedor`, `modelo`, `validacao` (IDs citados, IDs desconhecidos, números sem correspondência, tentativas) e `metricas` (relatórios e sugestões).

### 3.3. Serviço de LLM (`src/llm_service`) — Pessoa 3

O pacote não depende de FastAPI: recebe o JSON do contrato `OptimizeResponse` e devolve texto validado. A aplicação HTTP apenas converte schemas e mapeia erros para códigos HTTP.

| Módulo | Responsabilidade |
| --- | --- |
| `config.py` | Lê `.env`/variáveis: `GEMINI_API_KEY`, `GEMINI_MODEL`, timeout, limite de contexto, tokens e temperatura. |
| `client.py` | Interface `LLMProvider` (`generate(system, prompt) -> str`), `GeminiProvider` (SDK `google-genai`) e erros `LLMNotConfiguredError`, `LLMUnavailableError`, `LLMProviderError`. |
| `metrics.py` | Agregações determinísticas: métricas por veículo (utilização de carga/autonomia, folgas, tempo estimado, inversões de prioridade), consolidado diário/semanal, indicadores de melhoria e baseline do vizinho mais próximo. |
| `prompts.py` | Prompt de sistema e templates por tarefa; serializa o contexto em JSON compacto e aplica o limite de tamanho. |
| `validation.py` | Confere IDs citados contra o resultado e sinaliza números decimais ausentes dos dados. |
| `service.py` | `LLMService`: métricas → prompt → provedor → validação, com uma nova tentativa quando a resposta cita IDs inexistentes. |

Fluxo de cada chamada:

1. A API valida o corpo com os schemas Pydantic (o mesmo `OptimizeResponseSchema` devolvido pelo AG).
2. `metrics.py` calcula todos os números que podem aparecer no texto. A LLM nunca calcula rotas nem métricas.
3. `prompts.py` monta o prompt: regras fixas no _system prompt_ (pt-BR, uso exclusivo de `<dados>`, IDs reais, destaque às críticas, sem orientação clínica, aviso de plano não executável, dados de usuário tratados como dados) + template da tarefa + JSON do contexto. Histórico de convergência e coordenadas não são enviados.
4. O provedor gera o texto com temperatura baixa e tempo limite configurável.
5. `validation.py` confere os IDs. Se houver ID inexistente, repete a chamada uma vez informando os IDs permitidos; persistindo o erro, a API responde 502.

Mapeamento de erros na API: chave ausente, tempo limite, 429 e 5xx do provedor → 503; requisição recusada, resposta vazia, truncada ou bloqueada, ou IDs inválidos → 502; contexto acima de `LLM_MAX_CONTEXT_CHARS` → 413; `veiculo_id` inexistente → 404; corpo inválido → 422.

Baseline de comparação: `route_optimizer.nearest_neighbor_route` ordena as entregas a partir do depósito com a mesma distância Haversine × fator viário; um preenchimento guloso distribui essa ordem pela mesma frota usada pelo AG, respeitando carga e autonomia. A economia só é reportada quando o plano do AG é executável e o baseline atende todas as entregas. Veículos não usados pelo AG não constam na resposta e, por isso, não entram no baseline.

Para trocar de provedor, basta implementar `LLMProvider` e registrá-lo em `build_provider`.

### 3.4. Interface Web (`frontend/`) — Pessoa 4

- Construída em **ReactJS** (Vite + Tailwind CSS + `react-leaflet`).
- **Tela / Painel Principal:** Permite carregar cenários pré-configurados (JSON) ou editar entregas/veículos, disparar `POST /api/v1/routes/optimize` e acompanhar os resultados.
- **Mapa Interativo:** Plota o depósito, os pontos de entrega (diferenciados visualmente por prioridade crítica vs. regular) e as polilinhas coloridas por veículo sobre o mapa do OpenStreetMap.

- **Aba de Inteligência Logística:** Consome os _endpoints_ de LLM para exibir instruções de rota por motorista, relatórios de eficiência e o campo de perguntas em linguagem natural.

---

## 4. Contrato de Dados Padrão (JSON)

Para evitar retrabalho entre **Pessoa 2 $\rightarrow$ Pessoa 3 $\rightarrow$ Pessoa 4**, todos os módulos devem seguir este formato base de entrada e saída:

### Payload de Entrada (`OptimizeRequest`)

```json
{
  "deposito": {
    "id": "DEP-01",
    "nome": "Central de Distribuição Hospitalar",
    "lat": -23.55052,
    "lon": -46.633308
  },
  "veiculos": [
    {
      "id": "VEIC-01",
      "nome": "Furgão Refrigerado 01",
      "capacidade_max_kg": 150.0,
      "autonomia_max_km": 80.0
    },
    {
      "id": "VEIC-02",
      "nome": "Utilitário 02",
      "capacidade_max_kg": 200.0,
      "autonomia_max_km": 100.0
    }
  ],
  "entregas": [
    {
      "id": "ENT-01",
      "destino": "Hospital das Clínicas",
      "lat": -23.55779,
      "lon": -46.66879,
      "demanda_kg": 45.0,
      "prioridade": "critica",
      "descricao_carga": "Insulina e hemoderivados"
    },
    {
      "id": "ENT-02",
      "destino": "UBS Vila Mariana",
      "lat": -23.58912,
      "lon": -46.63471,
      "demanda_kg": 60.0,
      "prioridade": "regular",
      "descricao_carga": "Seringas e gazes"
    }
  ],
  "parametros_ag": {
    "tamanho_populacao": 100,
    "geracoes": 200,
    "taxa_mutacao": 0.15,
    "taxa_crossover": 0.9,
    "elitismo": 2,
    "seed": 42
  },
  "fator_distancia_viaria": 1.25
}
```

### Payload de Saída (`OptimizeResponse`)

```json
{
  "status": "feasible",
  "executavel": true,
  "deposito": {
    "id": "DEP-01",
    "nome": "Central de Distribuição Hospitalar",
    "lat": -23.55052,
    "lon": -46.633308
  },
  "fator_distancia_viaria": 1.25,
  "resumo": {
    "distancia_total_km": 42.8,
    "veiculos_utilizados": 2,
    "total_entregas": 2,
    "entregas_atendidas": 2,
    "entregas_criticas": 1,
    "distancia_ponderada_prioridade_km": 57.4,
    "restricoes_violadas": []
  },
  "rotas": [
    {
      "veiculo_id": "VEIC-01",
      "veiculo_nome": "Furgão Refrigerado 01",
      "distancia_km": 18.4,
      "distancia_retorno_km": 9.2,
      "autonomia_max_km": 80.0,
      "carga_total_kg": 45.0,
      "capacidade_max_kg": 150.0,
      "violacoes": [],
      "paradas": [
        {
          "ordem": 1,
          "entrega_id": "ENT-01",
          "destino": "Hospital das Clínicas",
          "lat": -23.55779,
          "lon": -46.66879,
          "prioridade": "critica",
          "demanda_kg": 45.0,
          "descricao_carga": "Insulina e hemoderivados",
          "distancia_trecho_km": 9.2,
          "distancia_acumulada_km": 9.2
        }
      ]
    }
  ],
  "historico_distancia_km": [52.1, 46.7, 42.8],
  "geracoes_executadas": 200,
  "tempo_execucao_ms": 340.0
}
```

Prioridades aceitas: `critica` e `regular`. Payload inválido retorna HTTP 422.
Quando a busca não encontra candidata factível, a resposta HTTP 200 usa
`status: "no_feasible_solution_found"` e `executavel: false`; as rotas retornadas
são diagnósticas e não devem ser executadas.

---

## 5. Estrutura Recomendada do Repositório Git

```text
postech-tech-challenge-fase2/
├── src/
│   ├── route_optimizer/          # AG, VRP, restrições, geo e benchmark offline
│   │   ├── __init__.py
│   │   ├── genetic_algorithm.py  # Operadores genéticos e loop evolutivo
│   │   ├── vrp_models.py         # Modelos de domínio para entregas, frota e rotas
│   │   ├── geo.py                # Haversine e matriz de distâncias
│   │   ├── vrp.py                # Decodificação multi-veículo e fitness com restrições
│   │   ├── benchmarks.py         # Instâncias e dados de benchmark offline
│   │   └── visualizer.py         # Visualizador local herdado do código base da FIAP
│   ├── medical_routes_api/       # Aplicação HTTP e schemas Pydantic
│   │   ├── __init__.py
│   │   ├── main.py               # App FastAPI, /health, CORS e otimização
│   │   ├── llm_routes.py         # Endpoints /api/v1/llm/...
│   │   └── schemas.py            # Contratos HTTP de entrada/saída
│   ├── llm_service/              # Pessoa 3: Prompts e integração com LLM
│   │   ├── __init__.py
│   │   ├── config.py             # Variáveis de ambiente / .env
│   │   ├── client.py             # Interface LLMProvider + Gemini
│   │   ├── metrics.py            # Agregações determinísticas e baseline
│   │   ├── prompts.py            # System prompt e templates
│   │   ├── validation.py         # Validação de IDs e números citados
│   │   └── service.py            # Orquestração métricas → prompt → validação
├── frontend/                     # Pessoa 4: Aplicação ReactJS + Leaflet
│   ├── package.json
│   └── src/
│       ├── components/           # Mapa, PainelFrota, ChatLLM, Relatorios
│       └── services/api.js
├── data/                         # Cenários JSON de exemplo (coordenadas reais)
│   └── cenario_sp_hospitais.json
├── tests/                        # Todos + Pessoa 5: Testes automatizados (pytest)
│   ├── test_geo.py
│   ├── test_constraints.py
│   ├── test_api_routes.py
│   └── test_llm_service.py
├── docs/                         # Pessoa 5: Diagramas, documentação e relatório técnico
│   └── arquitetura.md
├── notebooks/                    # Scripts/notebooks de demonstração e comparativos
├── pyproject.toml / requirements.txt
├── .env.example
└── README.md

```

---

## 6. Padrões de Engenharia para o Grupo

- **Ambiente Virtual e Dependências:** Utilizar `venv` ou `Poetry` na raiz do projeto Python, mantendo `requirements.txt` ou `pyproject.toml` sempre atualizado a cada nova biblioteca instalada (ex.: `fastapi`, `uvicorn`, `pydantic`, `numpy`, `pytest`).

- **Segurança de Credenciais:** Nunca comitar chaves de API da LLM no Git. Usar `.env` localmente e documentar as variáveis necessárias no `.env.example`.
- **Testes Automatizados (`pytest`):** Cada entrega deve incluir ao menos testes unitários básicos para sua camada (validação de restrições no AG, resposta HTTP 200 nos _endpoints_ FastAPI e formatação de _prompts_ da LLM).

## 7. Pontos de Atenção e Recomendações

- **Formalizar o VRP:** Definir a representação das rotas e garantir que cada entrega seja atendida exatamente uma vez, com origem e retorno ao depósito. Especificar quais restrições são rígidas, como tratar cenários inviáveis e como prioridade afeta o objetivo.
- **Explicitar a métrica geográfica:** Haversine calcula distância em linha reta; um fator de correção é apenas uma estimativa, não uma rota viária. Documentar essa limitação ou integrar uma fonte de roteamento real se forem necessárias distâncias e trajetos por ruas.
- **Consolidar o contrato da API:** Padronizar nomes e unidades dos campos. A saída deve esclarecer se inclui o retorno ao depósito, manter distâncias por trecho coerentes com os totais e estruturar as violações de restrições.
- **Manter o domínio desacoplado:** Usar modelos próprios no núcleo do otimizador e reservar schemas Pydantic para validar e converter dados na fronteira da API.
- **Validar resultados e uso da LLM:** A LLM deve receber métricas já calculadas; prompts, por si só, não garantem respostas factuais. Validar referências a veículos e entregas, limitar dados enviados e definir tratamento explícito para falhas do provedor.
- **Tornar benchmarks comparáveis:** Executar AG e heurísticas com o mesmo cenário, objetivo e restrições; registrar sementes e comparar múltiplas execuções, viabilidade, distância e tempo.
- **Integrar desde o início:** Congelar o contrato entre backend e frontend antecipadamente, manter testes em cada etapa e validar um fluxo mínimo ponta a ponta antes da fase final de entrega.
