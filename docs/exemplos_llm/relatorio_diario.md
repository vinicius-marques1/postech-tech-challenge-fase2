## Resumo executivo

O plano de roteamento diário da Central de Distribuição Hospitalar (depósito `DEP-01`) é totalmente executável e atendeu 100% das 10 entregas programadas, das quais 4 possuem prioridade **crítica**. A operação cobriu uma distância total de 114,58 km com tempo estimado de deslocamento de 229,2 minutos, utilizando 3 veículos. A utilização média da capacidade de carga da frota atingiu 78,0%, sem registros de violações de restrições. Em comparação com o baseline do vizinho mais próximo, a otimização gerou uma economia de 23,33 km (16,9%) na distância percorrida e de 46,7 minutos no tempo de deslocamento.

## Indicadores

| Indicador | Valor |
| :--- | :--- |
| **Distância Total** | 114,58 km |
| **Tempo de Deslocamento Estimado** | 229,2 min |
| **Entregas Atendidas (Totais / Críticas)** | 10 / 4 |
| **Utilização Média de Carga** | 78,0% |
| **Distância Baseline (Vizinho Mais Próximo)** | 137,91 km |
| **Economia vs. Baseline (km / %)** | 23,33 km (16,9%) |
| **Economia de Tempo vs. Baseline** | 46,7 min |

*Nota: As distâncias são estimativas Haversine com fator viário e os tempos consideram a velocidade média de 30,0 km/h.*

## Destaques por veículo

*   **`VEIC-01` (Furgão Refrigerado 01):**
    *   **Distância Total:** 40,6 km | **Tempo Estimado:** 81,2 min | **Distância de Retorno:** 9,99 km
    *   **Carga:** 105,0 kg de 150,0 kg (70,0% de utilização; 45,0 kg ociosos)
    *   **Autonomia:** 50,7% utilizada (39,4 km restantes de 80,0 km)
    *   **Entregas:** 3 paradas totais, sendo **2 entregas críticas** atendidas nas primeiras posições (ordens 1 e 2). Zero inversões de prioridade.
*   **`VEIC-02` (Utilitário 02):**
    *   **Distância Total:** 55,74 km (maior rota do dia) | **Tempo Estimado:** 111,5 min | **Distância de Retorno:** 7,42 km
    *   **Carga:** 170,0 kg de 200,0 kg (85,0% de utilização; 30,0 kg ociosos)
    *   **Autonomia:** 55,7% utilizada (44,26 km restantes de 100,0 km)
    *   **Entregas:** 4 paradas totais, sendo **1 entrega crítica** realizada na ordem 2. Registrou 1 inversão de prioridade.
*   **`VEIC-03` (Van 03):**
    *   **Distância Total:** 18,24 km (menor rota do dia) | **Tempo Estimado:** 36,5 min | **Distância de Retorno:** 6,19 km
    *   **Carga:** 115,0 kg de 150,0 kg (76,7% de utilização; 35,0 kg ociosos)
    *   **Autonomia:** 15,2% utilizada (101,76 km restantes de 120,0 km)
    *   **Entregas:** 3 paradas totais, sendo **1 entrega crítica** atendida na primeira posição (ordem 1). Zero inversões de prioridade.

## Pontos de atenção

*   **Violações de Restrições:** Nenhuma restrição foi violada (total de 0 violações).
*   **Ociosidade de Autonomia:** O veículo `VEIC-03` apresentou baixa utilização de sua capacidade de percurso (apenas 15,2% da autonomia utilizada, restando 101,76 km), enquadrando-se em autonomia ociosa com base no limite de 50,0%.
*   **Inversões de Prioridade:** Identificada 1 inversão de prioridade no veículo `VEIC-02`, onde a **entrega crítica** foi alocada na 2ª parada em vez de ser a primeira da rota.

## Recomendações

1.  **Ajustar a sequência de atendimento do `VEIC-02`:** Reordenar as paradas do veículo `VEIC-02` para garantir que a **entrega crítica** seja realizada na primeira parada, eliminando a inversão de prioridade identificada.
2.  **Reequilibrar a autonomia da frota:** Avaliar a realocação de rotas mais longas para o veículo `VEIC-03`, visto que ele utilizou apenas 15,2% dos seus 120,0 km de autonomia total.
3.  **Otimizar a ocupação de carga do `VEIC-01`:** Aproveitar os 45,0 kg de carga ociosa no `VEIC-01` (utilização de 70,0%) para absorver eventuais novas demandas de medicamentos na mesma região geográfica.
4.  **Manter o padrão de atendimento imediato de críticas nos veículos `VEIC-01` e `VEIC-03`:** Preservar a alocação atual dessas rotas, nas quais as **entregas críticas** foram atendidas nas ordens iniciais (1 e 2 no `VEIC-01`; 1 no `VEIC-03`).