# HospitalBridge v0.2.0 — Validação executada

Execução em 23 de novembro de 2026. O projeto usa dados sintéticos e contratos ERP fictícios.

## Testes automatizados

| Verificação | Ambiente | Resultado |
|---|---|---|
| Suíte Python e cobertura | Windows, Python 3.10.8, SQLite | 60 testes aprovados, 89% de cobertura medida |
| Suíte Python | Windows, Python 3.10.8, Psycopg 3.3.9, PostgreSQL 16 em Docker | 60 testes aprovados |
| Ruff | Windows, Python 3.10.8 | `ruff check src tests scripts analytics` aprovado |
| Instalação e migração no Compose | Python 3.10 na imagem, PostgreSQL 16 | Imagem compilada, serviço de migração concluído e API saudável |
| Integridade da entrega original | ZIP v0.1.0 | 69 arquivos verificados contra SHA-256 do manifesto original |

As suítes finais rodaram em uma cópia local conferida por hash com o projeto no G:. O teste HTTP com SQLite usou Uvicorn e uma base temporária. O teste PostgreSQL por HTTP usou a API instalada na imagem do Compose. A suíte PostgreSQL criou um schema temporário por teste em um banco local dedicado.

Os casos incluem migração em banco vazio, adoção de uma base v0.1.0, rejeição de schema divergente, reinício com reenvio idempotente, conflitos concorrentes, rollback após uma gravação parcial simulada, limite de tamanho, quarentena, papéis e isolamento por instituição.

```powershell
py -3.10 -m pytest --cov=hospitalbridge --cov-report=term-missing
py -3.10 -m ruff check src tests scripts analytics
# Para a suíte PostgreSQL, configure HB_TEST_DATABASE_URL para um banco de testes descartável.
py -3.10 -m pytest
```

## Fluxo por HTTP e navegador

1. Seis requisições simultâneas com a mesma chave e conteúdo retornaram um único job. O mesmo identificador com conteúdo diferente retornou HTTP 409. Um lote com horário sem fuso retornou HTTP 422 e apareceu na quarentena para o papel admin.
2. Os dois lotes de exemplo e quatro lotes gerados com seed 42 totalizaram **244 atendimentos aceitos**, **925 gravações FHIR** e **755 recursos distintos**. O lote inválido representou dois registros em quarentena.
3. A leitura FHIR paginada e o resumo da API conferiram com a contagem persistida. SQLite e PostgreSQL exportaram 7 jobs, 755 recursos e 46 grupos de atendimento. A conferência SQL no PostgreSQL encontrou zero referências a pacientes ausentes. A soma dos grupos no CSV foi 244.
4. O painel foi exercitado no Microsoft Edge via Playwright, com chave inválida, consulta autorizada, limpeza do campo de chave e viewport móvel de 390 px.

[HTTP e exportação SQLite](evidence/v0.2.0/http-sqlite.json) · [HTTP no Compose PostgreSQL](evidence/v0.2.0/http-postgresql.json) · [exportação PostgreSQL](evidence/v0.2.0/http-postgresql-local.json) · [captura do painel](evidence/v0.2.0/dashboard.png).

## Pendências da POC

Benchmark k6, validação oficial FHIR R4, execução com uma distribuição Synthea, PySpark/Databricks e integrações autorizadas permanecem como marcos do [roadmap](ROADMAP.md). A execução local verificou o comportamento do software com dados sintéticos. O [workflow de CI](https://github.com/Yuri-Fernando/HospitalBridge/actions/workflows/ci.yaml) registra as execuções hospedadas por revisão.

As [evidências da v0.1.0](evidence/unit_test_coverage.txt) preservam o histórico dos testes iniciais.
