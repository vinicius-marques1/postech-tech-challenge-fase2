# Cronograma Atualizado — Projeto 2: Otimização de Rotas Médicas

Prazo final da FIAP: **19/01/2027**.

---

## 1️⃣ Pessoa 1 — Algoritmo Genético _(Concluído — sem alterações)_

📅 **16/11 a 29/11 (14 dias)**

- Implementar o algoritmo genético a partir do código-base fornecido pela FIAP.
- Desenvolver seleção, crossover e mutação.
- Criar a função fitness para otimizar as distâncias.
- Garantir que o algoritmo consiga gerar rotas otimizadas.

**Entrega:** Algoritmo funcional para otimização de rotas (baseado no código da FIAP com visualização via `pygame`, localizado em `src/route_optimizer`).

---

## 2️⃣ Pessoa 2 — Restrições Logísticas + API FastAPI do AG

📅 **30/11 a 13/12 (14 dias)**

- Evoluir o AG em `src/route_optimizer` (preservando/desacoplando a lógica do `pygame` para uso programático) e incluir restrições logísticas:
- Prioridades de entrega (medicamentos críticos vs. insumos regulares).
- Limites de capacidade de carga dos veículos.
- Autonomia dos veículos (distância máxima percorrida).
- Suporte a múltiplos veículos (VRP) e cálculo geográfico com latitudes/longitudes reais (ex.: Haversine / matriz de distâncias).
- Integrar todas as restrições à função _fitness_ / representação do algoritmo genético.

- Criar a **API com FastAPI** expondo os _endpoints_ de otimização do AG (com schemas Pydantic claros de entrada e saída para rotas, veículos, entregas, distâncias e restrições).
- Definir o contrato de dados JSON de saída do AG para que a Pessoa 3 (LLM) e a Pessoa 4 (ReactJS) possam consumir com segurança.

**Entrega:** Algoritmo completo com restrições logísticas + API FastAPI do AG funcional e documentada.

---

## 3️⃣ Pessoa 3 — Integração com LLM _(Backend FastAPI)_

📅 **14/12 a 27/12 (14 dias)**

- Consumir os dados estruturados produzidos pela API/AG da Pessoa 2 e integrar uma LLM ao backend FastAPI.
- Gerar instruções detalhadas de entrega para os motoristas e equipes.
- Gerar relatórios diários/semanais sobre eficiência das rotas, economia de tempo e recursos.
- Implementar sugestões de melhorias logísticas com base nos padrões das rotas/restrições.
- Permitir perguntas em linguagem natural sobre as rotas e entregas via _endpoints_ da API (com _prompt engineering_ estruturado).

**Entrega:** Backend de otimização integrado com IA via FastAPI.

---

## 4️⃣ Pessoa 4 — Interface e Visualização _(ReactJS + Mapa)_

📅 **28/12 a 10/01 (14 dias)**

- Desenvolver a aplicação web em **ReactJS** consumindo os _endpoints_ do FastAPI (otimização/AG e LLM).
- Implementar visualização das rotas em um mapa (usando as coordenadas reais e biblioteca como Leaflet/MapLibre com OpenStreetMap).
- Exibir informações dos veículos, entregas (incluindo prioridades), autonomia/carga e distâncias.
- Integrar os resultados do algoritmo e da LLM na interface (instruções, relatórios, sugestões e chat de perguntas e respostas).
- Deixar a aplicação funcional e pronta para demonstração.

**Entrega:** Aplicação web em ReactJS integrada ao FastAPI com mapa e recursos de LLM.

---

## 5️⃣ Pessoa 5 — Organização, Benchmarks e Entrega Final

📅 **11/01 a 18/01 (8 dias)**

- Organizar e revisar o repositório Git (estrutura de pastas, ambiente virtual, diagrama de arquitetura e documentação da API/scripts/notebooks).

- Executar testes automatizados e validar o funcionamento geral do AG, restrições, API FastAPI, LLM e ReactJS.

- Realizar comparativos de desempenho com outras abordagens de roteamento (ex.: heurística construtiva / vizinho mais próximo / busca local) usando os mesmos cenários, demonstrados em notebook. Não é necessário criar endpoint de benchmark na API.

- Consolidar a documentação e o relatório técnico cobrindo todos os pontos exigidos para o Projeto 2.

- Organizar e gravar o vídeo demonstrativo de até 15 minutos (no ar no YouTube ou Vimeo, público ou não listado).

- Conferir todos os requisitos exigidos pela FIAP e preparar a submissão final até o prazo de **19/01/2027**.

**Entrega:** Projeto completo, testado, documentado, com comparativos, relatório técnico, vídeo e submissão pronta para envio.

---

### Observação sobre continuidade e responsabilidades

- Cada pessoa continua responsável por apoiar ajustes e correções pontuais na sua parte quando as etapas seguintes avançarem.
