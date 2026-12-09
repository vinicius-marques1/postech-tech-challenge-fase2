# Changelog

Este arquivo registra as alterações relevantes do projeto. As mudanças são
agrupadas por versão; enquanto não houver uma versão publicada, ficam na seção
**Não lançado**.

## Não lançado

### 2026-12-09

#### Corrigido

- Resultados enviados aos endpoints de LLM agora respeitam os limites da
  otimização (10 veículos, 30 paradas, histórico de até 201 valores) antes de
  calcular métricas.
- Baseline passa para o próximo veículo quando uma entrega não cabe no veículo
  vazio atual, em vez de marcá-la como não alocada.
- Instruções para um veículo só aceitam IDs da rota desse veículo.
- Validação de números preserva o sinal negativo (ex.: economia negativa).
- Validação detecta IDs inventados em qualquer formato quando citados após
  "entrega", "veículo", "parada" ou "depósito".
- `CORS_ALLOW_ORIGINS` definido apenas no `.env` passa a ser respeitado.

### 2026-12-08

#### Adicionado

- Pacote `llm_service` com interface `LLMProvider`, cliente Google Gemini
  (`google-genai`), prompts estruturados em pt-BR, métricas determinísticas,
  baseline do vizinho mais próximo e validação de IDs citados.
- Endpoints `POST /api/v1/llm/driver-instructions`, `/efficiency-report`
  (diário e semanal), `/improvement-suggestions` e `/ask`, com erros 502/503
  para falhas do provedor e 413 para contexto acima do limite.
- `GET /health` e CORS configurável por `CORS_ALLOW_ORIGINS`.
- `.env.example`, cenário `data/cenario_sp_hospitais.json`, script
  `scripts/demo_llm.py` e saídas reais em `docs/exemplos_llm/`.
- Testes com provedor fake e teste de integração real, executado só com
  `GEMINI_API_KEY`.

#### Alterado

- Resposta de `/api/v1/routes/optimize` inclui `deposito`,
  `fator_distancia_viaria` e `demanda_kg`/`descricao_carga` em cada parada; o
  `resumo` passou a ser um schema Pydantic tipado.

#### Corrigido

- O objetivo do VRP deixou de penalizar a chegada de entregas regulares, que
  podia incentivar o uso de veículos adicionais e aumentar a distância total
  apenas para antecipá-las. Em empate de custo para uma mesma ordem, a partição
  agora prefere usar menos veículos; entregas críticas mantêm o peso de urgência.
- README e guia de arquitetura atualizados para descrever o objetivo e sua
  preferência suave pelas entregas críticas.

#### Documentação atualizada

- README, guia de arquitetura (seções 2, 3.2, 3.3, 4 e 5) e coleção Postman
  cobrem a configuração da chave, os endpoints de LLM e o novo contrato.

### 2026-12-07

#### Adicionado

- Solver VRP com frota multi-veículo, prioridade ponderada, limites de carga e
  autonomia, matriz Haversine com fator viário e resposta diagnóstica para
  candidatas sem factibilidade.
- API FastAPI com `POST /api/v1/routes/optimize` e schemas Pydantic para cenários
  e planos de rota.
- Aplicação HTTP separada no pacote `medical_routes_api`; dependências FastAPI,
  Pydantic e Uvicorn isoladas no extra opcional `api`.
- Testes para o solver VRP, geografia e contrato HTTP.
- Coleção Postman importável em `docs/postman_collection.json`, incluindo casos
  factíveis, não factíveis, validação e cenário de limite 30x10.
- Demonstração de VRP no notebook `notebooks/01_algoritmo_genetico.ipynb`.

#### Documentação atualizada

- README, cronograma e guia de arquitetura atualizados para descrever a API,
  responsabilidades, contratos e comparativos offline.

#### Corrigido

- Solver agora prioriza partições factíveis, otimiza a mesma soma de custos
  usada pelo fitness e reutiliza cálculos de partições; testes de regressão
  cobrem factibilidade, objetivo composto e cache.
- README e guia de arquitetura esclarecem o critério de partição e que os limites
  da API síncrona controlam o tamanho da entrada, mas não garantem latência fixa.
- Cenários cuja soma total das demandas transborda o limite de ponto flutuante
  são rejeitados antes da otimização com soma exata independente da ordem; as
  cargas das rotas usam soma compensada. Testes cobrem o caso de reordenação no
  domínio e na API.

### 2026-12-05

#### Adicionado

- `docs/cronograma.md`: cronograma com etapas, prazos, responsabilidades e
  entregas do projeto.
- `docs/guia_de_arquitetura.md`: guia da arquitetura proposta, incluindo
  componentes, contratos de dados e práticas de engenharia.
