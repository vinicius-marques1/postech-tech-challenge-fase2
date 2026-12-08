## Resumo executivo

O plano operacional semanal apresentou **viabilidade total**, com todos os 3 dias de operação classificados como executáveis (`executavel: true`) a partir da Central de Distribuição Hospitalar (ID: `DEP-01`). No consolidado do período, foram realizadas 24 entregas (100% de atendimento), das quais **9 são medicamentos/insumos de prioridade crítica**, totalizando 960,0 kg transportados. A operação percorreu uma distância total de 305,0 km com um tempo total estimado de deslocamento de 610,0 minutos, alcançando uma utilização média de carga de 71,3%. Em relação ao baseline do vizinho mais próximo, o modelo gerou uma economia consolidada de 44,44 km (12,7%) e 88,9 minutos salvos.

## Indicadores

| Indicador | Valor Consolidado |
| :--- | :--- |
| **Distância total** | 305,0 km |
| **Tempo de deslocamento estimado** | 610,0 min |
| **Entregas atendidas / críticas** | 24 / **9 críticas** |
| **Utilização média de carga** | 71,3% |
| **Comparação com baseline (vizinho mais próximo)** | Economia de 44,44 km (12,7%) e 88,9 min (`comparavel: true`) |

## Destaques por dia

* **Segunda-feira (Seg):** 
  * Status: Executável. Distância total de 114,58 km; tempo estimado de 229,2 min; 10 entregas atendidas (**4 críticas**); 390,0 kg transportados; utilização de carga de 78,0%. 
  * Frota utilizada: `VEIC-01` (40,6 km, 105,0 kg, **2 críticas** nas ordens [1, 2]), `VEIC-02` (55,74 km, 170,0 kg, **1 crítica** na ordem [2]) e `VEIC-03` (18,24 km, 115,0 kg, **1 crítica** na ordem [1]).
  * Economia vs. baseline: 23,33 km (16,9%) e 46,7 min (baseline: 137,91 km).
* **Terça-feira (Ter):** 
  * Status: Executável. Distância total de 89,75 km; tempo estimado de 179,5 min; 7 entregas atendidas (**3 críticas**); 315,0 kg transportados; utilização de carga de 63,0%.
  * Frota utilizada: `VEIC-01` (14,08 km, 90,0 kg, **1 crítica** na ordem [1]), `VEIC-02` (20,02 km, 85,0 kg, **1 crítica** na ordem [1]) e `VEIC-03` (55,65 km, 140,0 kg, **1 crítica** na ordem [1]).
  * Economia vs. baseline: 8,05 km (8,2%) e 16,1 min (baseline: 97,8 km).
* **Quarta-feira (Qua):** 
  * Status: Executável. Distância total de 100,67 km; tempo estimado de 201,3 min; 7 entregas atendidas (**2 críticas**); 255,0 kg transportados; utilização de carga de 72,9%.
  * Frota utilizada: `VEIC-01` (38,9 km, 60,0 kg, **1 crítica** na ordem [1]) e `VEIC-02` (61,77 km, 195,0 kg, **1 crítica** na ordem [1]).
  * Economia vs. baseline: 13,06 km (11,5%) e 26,1 min (baseline: 113,73 km).

## Pontos de atenção

* **Violações de restrição:** Nenhuma restrição operacional foi violada (`total_restricoes_violadas: 0`).
* **Inversões de prioridade em entregas críticas:** Identificada 1 inversão de prioridade no veículo `VEIC-02` na Segunda-feira, onde a entrega crítica foi alocada na ordem [2] da rota.
* **Ociosidade de carga:** 
  * Na Terça-feira, o veículo `VEIC-02` operou com utilização de carga de apenas 42,5% (85,0 kg de 200,0 kg; ociosidade de 115,0 kg).
  * Na Quarta-feira, o veículo `VEIC-01` operou com utilização de carga de 40,0% (60,0 kg de 150,0 kg; ociosidade de 90,0 kg).
* **Ociosidade de autonomia:** Constatada subutilização de autonomia em diversos veículos ao longo da semana, com destaque para a Segunda-feira no `VEIC-03` (15,2% de uso; 101,76 km restantes de autonomia) e na Terça-feira no `VEIC-01` (17,6% de uso; 65,92 km restantes) e `VEIC-02` (20,0% de uso; 79,98 km restantes).

## Recomendações

1. **Ajustar a sequência de paradas do veículo `VEIC-02` na Segunda-feira:** Reordenar as paradas para que a **entrega crítica** (atualmente na ordem [2]) seja executada na primeira parada, eliminando a inversão de prioridade informada.
2. **Consolidar demandas nos dias com baixa utilização de capacidade:** Reavaliar a necessidade do envio de 3 veículos na Terça-feira, visto que a carga ociosa do `VEIC-02` foi de 115,0 kg (42,5% de ocupação), buscando reagrupar paradas para elevar a utilização de carga (atualmente em 63,0% no dia).
3. **Revisar o dimensionamento do veículo `VEIC-01` na Quarta-feira:** A carga transportada pelo `VEIC-01` foi de apenas 60,0 kg (40,0% da capacidade de 150,0 kg), sugerindo o uso de modal menor ou transferência de volume quando viável.
4. **Otimizar o uso de autonomia da frota:** Aproveitar a expressiva folga de autonomia dos veículos (como o `VEIC-03` na Segunda-feira com 101,76 km restantes) para absorver paradas mais distantes e reduzir a quilometragem total dos veículos de maior rodagem.