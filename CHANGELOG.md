# Changelog

Este arquivo registra as alterações relevantes do projeto. As mudanças são
agrupadas por versão; enquanto não houver uma versão publicada, ficam na seção
**Não lançado**.

## Não lançado

### Adicionado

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
- `docs/cronograma.md`: cronograma com etapas, prazos, responsabilidades e
  entregas do projeto.
- `docs/guia_de_arquitetura.md`: guia da arquitetura proposta, incluindo
  componentes, contratos de dados, diagrama atualizado e benchmark offline.
