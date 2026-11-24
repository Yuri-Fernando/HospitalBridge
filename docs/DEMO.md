# Demonstração técnica do HospitalBridge

Use uma instância local nova com dados exclusivamente sintéticos. O [guia de execução](../README.md) mostra como inicializar SQLite ou PostgreSQL no Docker Compose.

## Carregar os exemplos e consultar

1. Execute `python scripts/seed_demo.py`. ERP A recebe dois atendimentos e grava nove recursos. ERP B recebe dois atendimentos e grava seis recursos.
2. Abra `/docs` para consultar o contrato e `/demo` para ver o painel. Use `demo-reader-key` no painel.
3. Use a [coleção Postman](../postman/HospitalBridge.postman_collection.json) para consultar `Patient`, `Encounter`, `Observation` e `Condition`.
4. Consulte `/api/v1/analytics/summary` e compare as contagens com o painel.

## Verificar reenvio e erros

- Reenvie o lote do ERP A com o mesmo conteúdo e a mesma chave. A resposta aponta para o job original.
- Envie um conteúdo diferente com essa chave. A API retorna HTTP 409.
- Envie [o lote inválido](../examples/invalid_batch.json) para `erp_a` com uma chave nova. A API retorna HTTP 422 e a visão administrativa de quarentena mostra os metadados do job.
- Consulte a auditoria com a credencial de administrador. As chaves de exemplo são destinadas à execução em localhost.

## Conferir a exportação

Gere os lotes de seed 42 e exporte as camadas analíticas conforme o [README](../README.md). Compare os atendimentos do resumo da API e a soma da coluna `count` em `gold_encounters_daily.csv`. O [relatório de validação](VALIDATION_REPORT.md) detalha o cenário, as contagens e as limitações.
