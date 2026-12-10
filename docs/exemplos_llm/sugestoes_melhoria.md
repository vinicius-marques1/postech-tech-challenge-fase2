## Diagnóstico

Com base nos dados das operações logísticas da **Central de Distribuição Hospitalar (DEP-01)** ao longo de 3 dias (Segunda, Terça e Quarta), identificam-se os seguintes padrões de desempenho e subutilização:

* **Ociosidade de Autonomia Significativa:** Em todos os dias analisados, os veículos apresentam utilização de autonomia significativamente abaixo do limite disponível. 
  * Na Segunda-feira (Seg), o veículo **VEIC-03** teve apenas **15.2%** de utilização de sua autonomia (18.24 km percorridos de 120.0 km possíveis), restando 101.76 km.
  * Na Terça-feira (Ter), todos os veículos (**VEIC-01**, **VEIC-02** e **VEIC-03**) apresentaram autonomia ociosa: **VEIC-01** usou **17.6%** (14.08 km de 80.0 km), **VEIC-02** usou **20.0%** (20.02 km de 100.0 km) e **VEIC-03** usou **46.4%** (55.65 km de 120.0 km).
  * Na Quarta-feira (Qua), o **VEIC-01** utilizou apenas **48.6%** da sua autonomia (38.9 km de 80.0 km).
* **Ociosidade de Carga Capacitiva:** 
  * Na Terça-feira (Ter), o **VEIC-02** registrou utilização de carga de apenas **42.5%** (85.0 kg transportados de 200.0 kg de capacidade, com 115.0 kg de carga ociosa).
  * Na Quarta-feira (Qua), o **VEIC-01** registrou apenas **40.0%** de utilização de carga (60.0 kg transportados de 150.0 kg de capacidade, deixando 90.0 kg ociosos).
* **Inversão de Prioridade em Entregas Críticas:**
  * Na Segunda-feira (Seg), no **VEIC-02**, ocorreu **1 inversão de prioridade**. A entrega crítica (medicamento crítico) foi alocada na **posição 2** da rota (`ordens_das_criticas: [2]`), em um percurso total de 4 paradas.
* **Priorização Adequada das Entregas Críticas nos Demais Casos:**
  * Nos outros veículos e dias (**VEIC-01** e **VEIC-03** na Seg; **VEIC-01**, **VEIC-02** e **VEIC-03** na Ter; **VEIC-01** e **VEIC-02** na Qua), as entregas críticas foram atendidas na **posição 1** (`ordens_das_criticas: [1]`).

---

## Sugestões Priorizadas

| Prioridade | Sugestão Operacional | Evidência nos Dados | Impacto Esperado (Qualitativo) |
| :--- | :--- | :--- | :--- |
| **Alta** | Reordenar a rota do veículo **VEIC-02** no dia de Segunda-feira para atender a entrega crítica na 1ª parada. | **VEIC-02** (Seg) apresentou 1 inversão de prioridade com a entrega crítica posicionada na ordem 2 de 4 paradas. | Redução do tempo de trânsito até o medicamento crítico, eliminando a inversão de prioridade e garantindo atendimento prioritário. |
| **Média** | Consolidar a operação e dimensionar a frota ativa em dias de baixa demanda de volume. | Na Terça-feira, foram usados 3 veículos com baixa utilização de carga e autonomia (**VEIC-02** com 42.5% de carga e **VEIC-01** com 17.6% de autonomia). Na Quarta-feira, utilizaram-se 2 veículos. | Maior eficiência da frota ativa, melhor aproveitamento do espaço útil dos veículos e redução de custos operacionais com viagens desnecessárias. |
| **Baixa** | Redistribuir a alocação de cargas e itinerários entre os veículos da frota. | Na Quarta-feira, **VEIC-02** operou quase no limite máximo (**97.5%** da carga, 195.0 kg de 200.0 kg) enquanto **VEIC-01** ficou com apenas **40.0%** (60.0 kg de 150.0 kg). | Equilíbrio no desgaste dos veículos, redução da margem de risco por excesso de carga e melhor distribuição de volume de trabalho entre a equipe de motoristas. |

---

## Riscos para Entregas Críticas

* **Atraso na Entrega de Medicamentos Críticos por Inversão de Ordem:** No veículo **VEIC-02** (Segunda-feira), a entrega crítica foi agendada para a parada 2 de 4. Como a rota total do **VEIC-02** tem duração estimada de **111.5 minutos** e percorre **55.74 km**, o atendimento não prioritário expõe a unidade de saúde a tempos de espera maiores em relação a veículos que realizam a entrega crítica no 1º ponto de parada.
* **Vulnerabilidade em Veículos com Capacidade Limite:** Na Quarta-feira, o **VEIC-02** transportou **195.0 kg** (utilização de 97.5% da capacidade máxima de 200.0 kg) e conteve 1 entrega crítica. Operar próximo ao limite de carga pode comprometer a flexibilidade do veículo em caso de imprevistos operacionais ou necessidades de remanejo de insumos críticos.