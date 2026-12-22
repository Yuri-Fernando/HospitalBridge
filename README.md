# 🏥 HospitalBridge — Integração e interoperabilidade de dados hospitalares

### Python 3.10 · FastAPI · SQLAlchemy · Alembic · SQLite · PostgreSQL · HL7 FHIR R4 · Docker Compose

![Status](https://img.shields.io/badge/status-em%20desenvolvimento-yellow)
[![CI](https://github.com/Yuri-Fernando/HospitalBridge/actions/workflows/ci.yaml/badge.svg)](https://github.com/Yuri-Fernando/HospitalBridge/actions/workflows/ci.yaml)
[![Validação local](https://img.shields.io/badge/testes%20locais-60%20por%20banco-0a8a0a)](docs/VALIDATION_REPORT.md)
![Versão](https://img.shields.io/badge/vers%C3%A3o-v0.2.0-64748b)
[![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-2563eb)](LICENSE)

<p align="center">
  <a href="docs/evidence/v0.2.0/dashboard.png"><img src="docs/evidence/v0.2.0/dashboard.png" width="100%" alt="Painel HospitalBridge com inventário FHIR, lotes de integração e reconciliação por origem ERP"></a>
  <br>
  <em>Captura do painel local no Microsoft Edge, com indicadores de lotes sintéticos dos dois ERPs fictícios.</em>
</p>

## 🟡 Status

**Em desenvolvimento · prova de conceito de interoperabilidade hospitalar com dados exclusivamente sintéticos.**

| Frente | Situação na v0.2.0 | Evidência ou próximo critério |
|---|---|---|
| Ingestão HTTP e contratos ERP A/B | Implementados e validados localmente | Lotes aceitos, reenvios, conflitos e quarentena |
| Persistência SQLite e PostgreSQL | Validada nos dois bancos | Migração, adoção de base legada, rollback e Compose com volume novo |
| Recursos FHIR R4 | Subconjunto estrutural disponível | Validação oficial de perfis permanece no roadmap |
| Painel e exportação | Verificados com dados sintéticos | Consulta autorizada, CSV/NDJSON e reconciliação SQL |
| Synthea | Conversor offline limitado | Execução com dados gerados por uma distribuição oficial é um marco futuro |
| Processamento distribuído | Script PySpark opcional disponível | Execução PySpark e materialização Delta em Databricks permanecem no roadmap |

## Descrição / Contexto

Sistemas hospitalares podem representar o mesmo evento administrativo com nomes de campos, códigos e formatos diferentes. O HospitalBridge simula essa situação com dois contratos JSON independentes. A aplicação transforma os lotes em um modelo canônico, registra a origem e disponibiliza recursos normalizados, indicadores operacionais e arquivos para análise.

## 🧭 Origem do Projeto

Projeto independente de engenharia de integração. O recorte usa atendimento, paciente e medições como entidades para estudar ingestão transacional, integridade referencial, isolamento entre instituições e verificação de contagens ao longo do fluxo.

## 🎯 Objetivo

Demonstrar o fluxo completo desde a chegada de um lote até a reconciliação entre registros aceitos, gravações e recursos persistidos. A mesma entrada deve produzir identificadores estáveis dentro de uma instituição e origem, e falhas do lote devem preservar a integridade dos recursos já gravados.

## 🔬 Linha de Desenvolvimento

1. Definir dois contratos de entrada e um modelo canônico com validação de estrutura e datas.
2. Aplicar pseudonimização por instituição e origem e gerar quatro tipos de recursos FHIR.
3. Implementar migrações de banco, reenvio idempotente, quarentena e auditoria.
4. Comparar API, painel, SQL e exportação usando a mesma população sintética.
5. Evoluir contratos versionados, qualidade de dados e validação oficial de interoperabilidade.

## 🏗️ Arquitetura

```mermaid
flowchart LR
  A["ERP A fictício"] --> API["API de ingestão"]
  B["ERP B fictício"] --> API
  API --> V["Autorização e validação"]
  V --> M["Modelo canônico e pseudônimos"]
  M --> D[("SQLite ou PostgreSQL")]
  V --> Q["Quarentena com metadados"]
  Q --> D
  D --> R["Leitura FHIR"]
  D --> P["Painel e reconciliação"]
  D --> E["Exportação Bronze, Silver e Gold"]
```

| Camada | Responsabilidade |
|---|---|
| API e segurança | Identificar instituição e papel pelo Bearer, limitar a entrada e sanitizar erros |
| Adaptadores e transformação | Validar os contratos, normalizar horários em UTC e mapear campos para recursos |
| Persistência | Executar migrações, registrar jobs e gravações atômicas e preservar associações |
| Consulta e análise | Expor leitura FHIR, indicadores segregados por instituição e arquivos de exportação |

[A arquitetura detalha tabelas, pseudonimização e regras de mapeamento.](docs/ARCHITECTURE.md)

## ⚙️ Funcionamento

1. O integrador envia um lote à rota da origem com uma credencial de ingestão e uma chave de idempotência.
2. A API vincula a chave à instituição e à origem. Reenvios iguais retornam o mesmo job, inclusive sob concorrência. Uma chave reutilizada com conteúdo diferente retorna HTTP 409.
3. O adaptador valida todo o lote, converte datas com fuso para UTC e gera pseudônimos HMAC-SHA256. Se algum registro for inválido, a transação registra o job e os metadados de quarentena.
4. A persistência protege vínculos entre instituições, pacientes e atendimentos. Falhas durante a gravação provocam rollback.
5. A API de consulta expõe recursos paginados e totais da instituição. Um registro aceito pode gerar várias gravações. Atualizar um atendimento com chave nova pode aumentar as gravações sem alterar o total de atendimentos distintos.

### Rotas principais

| Método e rota | Acesso | Retorno |
|---|---|---|
| GET `/healthz` | Aberto localmente | Saúde e modo de execução |
| POST `/api/v1/ingest/{source}` | Ingest ou Admin | Job do lote, quantidade recebida e recursos gravados |
| GET `/api/v1/jobs/{job_id}` | Reader ou Admin | Resultado do job da instituição |
| GET `/api/v1/audit` e `/api/v1/quarantine` | Admin | Eventos de auditoria e metadados da quarentena |
| GET `/fhir/metadata` | Reader ou Admin | CapabilityStatement do subconjunto |
| GET `/fhir/{resource_type}/{id}` | Reader ou Admin | Recurso individual |
| GET `/fhir/{resource_type}` | Reader ou Admin | Busca com `patient`, `_count` e `_offset` |
| GET `/api/v1/analytics/summary` | Reader ou Admin | Resumo de recursos, jobs e reconciliação por origem |
| GET `/api/v1/catalog/mappings` | Reader ou Admin | Catálogo de mapeamentos |
| GET `/demo` | Interface aberta localmente | Indicadores consultados com Bearer Reader ou Admin |

O limite da ingestão é de 1 MiB por requisição, 100 registros por lote e 25 medições por registro. Consulte o [runbook](docs/RUNBOOK.md) para os códigos HTTP e os procedimentos de reenvio.

## 📡 Dados e Contratos

Os exemplos do [ERP A](examples/erp_a.json) e do [ERP B](examples/erp_b.json) foram criados para esta demonstração.

| Conceito | ERP A | ERP B | Destino |
|---|---|---|---|
| Identificador externo de paciente | `id_paciente` | `cd_pessoa` | `Patient.id` pseudonimizado |
| Identificador de atendimento | `id_atendimento` | `nr_atendimento` | `Encounter.id` pseudonimizado |
| Entrada | `dt_entrada` | `data_admissao` | `Encounter.period.start` em UTC |
| Medições | `observacoes[]` | `medidas[]` | Recursos `Observation` |
| Código de condição | `cid_principal` | `codigo_diagnostico` | `Condition.code` com código fornecido pela origem |

O identificador de um paciente é estável dentro da combinação de instituição, origem e chave HMAC. O modelo de entrada exclui campos de nome, CPF e endereço. O catálogo e as regras por tipo de recurso estão na [documentação de arquitetura](docs/ARCHITECTURE.md).

## 🖥️ Aplicação

O painel em `/demo` reúne recursos persistidos, lotes concluídos e em quarentena, além da reconciliação por ERP. Use a chave de consulta local para recuperar os indicadores da instituição.

- [Swagger local](http://127.0.0.1:8000/docs) para explorar o contrato HTTP.
- [Painel local](http://127.0.0.1:8000/demo) para consultar a reconciliação.
- [Coleção Postman](postman/HospitalBridge.postman_collection.json) para repetir as requisições.

## 🧠 Verificação / Modelagem

Os testes cobrem adaptação, migração e compatibilidade de schema, autorização por papel, isolamento entre instituições, reenvio simultâneo, conflito de vínculos, rollback e exportação. A reconciliação do cenário de escala foi conferida por SQL no PostgreSQL e pela soma dos grupos exportados em CSV.

```bash
python -m pytest -q
python -m pytest --cov=hospitalbridge --cov-report=term-missing
python -m ruff check src tests scripts analytics
```

A suíte usa SQLite por padrão. Para repetir com PostgreSQL descartável, instale `.[qa,postgres]` e configure `HB_TEST_DATABASE_URL`. Cada teste cria um schema isolado. A [matriz de testes](docs/TEST_MATRIX.md) e a [validação executada](docs/VALIDATION_REPORT.md) descrevem a cobertura funcional.

## 🧪 Desenvolvimento Experimental

O gerador determinístico cria atendimentos fictícios e um manifesto de lotes. A execução registrada combinou quatro atendimentos de exemplo e 240 gerados com seed 42. O lote inválido foi submetido em separado para exercitar a quarentena. O teste com seis requisições simultâneas verificou idempotência no fluxo HTTP.

A exportação lê jobs e recursos no mesmo estado do banco. Bronze contém metadados de ingestão, Silver contém recursos pseudonimizados e Gold agrupa atendimentos por data, origem e classe. O conversor experimental de Bundles aceita um subconjunto de pacientes, atendimentos e observações numéricas.

## 🛠️ Tecnologias

| Componente | Ferramentas |
|---|---|
| API e contratos | Python 3.10, FastAPI, Uvicorn, Pydantic v2 e OpenAPI |
| Persistência | SQLAlchemy 2, Alembic, SQLite, PostgreSQL 16 e Psycopg |
| Interoperabilidade | Estruturas HL7 FHIR R4, HMAC-SHA256 e normalização em UTC |
| Interface e análises | HTML, CSS, JavaScript, SQL, CSV, NDJSON e PySpark opcional |
| Validação e execução | pytest, Ruff, Playwright, Docker Compose, GitHub Actions e roteiro k6 |

## 📊 Resultados

| Medida | Resultado observado |
|---|---:|
| Testes locais em SQLite | 60 aprovados |
| Mesma suíte em PostgreSQL | 60 aprovados |
| Cobertura de instruções medida em SQLite | 89% |
| Atendimentos aceitos no cenário sintético | 244 |
| Gravações de recursos FHIR | 925 |
| Recursos distintos persistidos | 755 |
| Lotes concluídos / em quarentena | 6 / 1 |
| Grupos de atendimento exportados em Gold | 46 |
| Referências a pacientes ausentes na conferência SQL | 0 |

A contagem de recursos distintos inclui 74 pacientes, 244 atendimentos, 244 observações e 193 condições. A execução local e seu ambiente estão documentados no [relatório de validação](docs/VALIDATION_REPORT.md).

## 🖼️ Evidências

| Evidência | O que permite conferir |
|---|---|
| [Painel no navegador](docs/evidence/v0.2.0/dashboard.png) | Inventário, lotes, reconciliação e estado de consulta |
| [Suíte SQLite](docs/evidence/v0.2.0/pytest-sqlite.txt) · [Suíte PostgreSQL](docs/evidence/v0.2.0/pytest-postgresql.txt) | Resultados automatizados e cobertura medida |
| [HTTP e exportação SQLite](docs/evidence/v0.2.0/http-sqlite.json) | Resultado de ingestão, leitura e agregação |
| [HTTP com PostgreSQL no Compose](docs/evidence/v0.2.0/http-postgresql.json) · [Exportação PostgreSQL](docs/evidence/v0.2.0/http-postgresql-local.json) | Reconciliação e consistência entre ambientes |
| [Workflow de CI](https://github.com/Yuri-Fernando/HospitalBridge/actions/workflows/ci.yaml) | Status dos jobs hospedados por revisão |

## 🚀 Aplicações

- Exercitar integração de contratos heterogêneos com fixtures sintéticas.
- Validar reenvios, isolamento, conflitos e comportamento transacional em dois bancos.
- Demonstrar reconciliação de dados e observabilidade operacional para integrações em lote.
- Usar os arquivos normalizados como entrada para experimentos de qualidade em engenharia de dados.

## 🔭 Visão de Longo Prazo

Evoluir para adaptadores versionados, validação FHIR reproduzível, rastreabilidade por lote e processamento durável. Qualquer piloto com sistemas hospitalares depende de interfaces oficialmente autorizadas, homologação e controles de segurança e governança adequados.

## 🗺️ Roadmap

| Prioridade | Entrega | Critério de avanço |
|---|---|---|
| P0 | Qualidade com dados Synthea | Reconciliação de pelo menos 100 atendimentos sintéticos e registro de rejeições |
| P1 | Contratos versionados, conformidade FHIR e processamento durável | Testes de compatibilidade, relatório do validador e reenvio após falha |
| P2 | Delta Lake, qualidade de dados e governança | Execução comprovada e contagens conferidas com SQL |
| P3 | Piloto autorizado | Contrato, documentação oficial, homologação e aceite |

[Roadmap técnico completo](docs/ROADMAP.md)

## 🕓 Histórico e Mudanças

| Versão | Entrega |
|---|---|
| v0.1.0 | Contratos sintéticos, API, recursos FHIR, painel, auditoria e exportação |
| v0.2.0 | Migrações Alembic, concorrência, rollback, sanitização de erros, reconciliação e validação em dois bancos |

[Changelog](CHANGELOG.md)

## 🔮 Próximos Passos

Gerar uma base reproduzível com Synthea, registrar a procedência e os recursos descartados e comparar o resultado com a validação oficial FHIR R4. O catálogo de mapeamentos versionados pode então apoiar os testes de evolução dos adaptadores.

## ▶️ Como rodar localmente

### Windows PowerShell com SQLite

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[qa]"
.\.venv\Scripts\python.exe -m hospitalbridge.migrate
.\.venv\Scripts\python.exe -m uvicorn hospitalbridge.app:app --host 127.0.0.1 --port 8000
```

Em outro terminal, execute `.\.venv\Scripts\python.exe scripts\seed_demo.py`. No Linux, use `python3.10 -m venv .venv`, ative com `source .venv/bin/activate` e substitua o caminho do executável por `python`.

### Docker Compose com PostgreSQL

```bash
docker compose up --build --wait
python scripts/seed_demo.py
```

A API fica disponível em `127.0.0.1:8000`. O serviço `migrate` prepara o banco antes da inicialização. Use `HB_PORT` para alterar a porta do host. Para encerrar com o volume preservado, use `docker compose down`.

### Consulta de demonstração

| Papel | Chave de exemplo, para localhost |
|---|---|
| Ingest | `demo-ingest-key` |
| Reader | `demo-reader-key` |
| Admin | `demo-admin-key` |

```powershell
curl.exe -H "Authorization: Bearer demo-reader-key" "http://127.0.0.1:8000/api/v1/analytics/summary"
curl.exe -H "Authorization: Bearer demo-reader-key" "http://127.0.0.1:8000/fhir/Encounter?_count=5"
```

### Gerar e exportar um cenário

```bash
python scripts/generate_synthetic.py --count 240 --seed 42 --output artifacts/generated
python scripts/ingest_batches.py --input artifacts/generated
python scripts/export_medallion.py --output exports
```

A exportação do exemplo lê o SQLite configurado localmente. Para exportar de PostgreSQL, execute o utilitário em um ambiente com o driver opcional e acesso ao banco de demonstração, com `HB_DATABASE_URL` configurada.

## 📁 Estrutura do Repositório

```text
HospitalBridge/
├── src/hospitalbridge/     # API, contratos, segurança, migrações e painel
├── tests/                  # suítes de contratos e integração
├── scripts/                # carga, geração, ingestão, conversão e exportação
├── sql/                    # consultas PostgreSQL de reconciliação e qualidade
├── analytics/              # processamento opcional em PySpark
├── examples/               # fixtures e lotes de exemplo
├── loadtest/               # roteiro de carga k6
├── postman/                # coleção de requisições
├── docs/                   # arquitetura, roadmap, runbook e evidências
├── .github/workflows/      # SQLite em Windows e Linux, PostgreSQL em Linux
└── compose.yaml · Dockerfile · pyproject.toml · .env.example · CHANGELOG.md · LICENSE
```

Não versionado (ver [`.gitignore`](.gitignore)): `.env`, bancos locais (`*.db`, `*.sqlite*`), `artifacts/` e `exports/`, `docs/archive/`, cobertura, caches Python e ambientes virtuais.

## 📚 Documentação

| Documento | Conteúdo |
|---|---|
| [Arquitetura](docs/ARCHITECTURE.md) | Domínios, dados, mapeamento e transações |
| [Guia de demonstração](docs/DEMO.md) | Roteiro reproduzível de ingestão, consulta e reconciliação |
| [Runbook](docs/RUNBOOK.md) | Operação local, migração e diagnóstico |
| [Segurança e privacidade](docs/SECURITY_LGPD.md) | Modelo de ameaças e controles da POC |
| [Referências técnicas](docs/RESEARCH_REFERENCES.md) | Fontes de especificação e dados |
| [Relatório de validação](docs/VALIDATION_REPORT.md) · [Matriz de testes](docs/TEST_MATRIX.md) | Ambientes, comandos, resultados e limites |
| [Roadmap](docs/ROADMAP.md) | Prioridades e critérios técnicos de aceite |

## ⚠️ Limitações

- A POC usa contratos ERP fictícios e dados exclusivamente sintéticos. Integrações com fornecedores hospitalares exigem homologação própria.
- O subconjunto FHIR cobre quatro tipos e operações limitadas de leitura. Perfis, serviços de terminologia e validação oficial permanecem planejados.
- O isolamento por instituição e a pseudonimização demonstram decisões técnicas. Uso com dados reais exigiria controles institucionais, avaliação de segurança e governança de dados.
- Os números descrevem um cenário determinístico de teste. Capacidade, latência e desempenho sustentado exigem benchmarks específicos.

## Status Final

**🟡 Em desenvolvimento.** O fluxo de ingestão, leitura, reconciliação e exportação da v0.2.0 está disponível localmente em SQLite e PostgreSQL, com demonstração reproduzível.

## Contexto / Observações

A combinação de instituição e origem define o escopo das identidades e das métricas. A versão atual mede integridade operacional e qualidade dos contratos dentro desse escopo.

## 🔗 Projetos Relacionados

| Projeto | Relação |
|---|---|
| [ReconPilot AI](https://github.com/Yuri-Fernando/reconpilot-ai) | Reconciliação determinística e trilha de decisões |
| [BuildingEdge BMS Lab](https://github.com/Yuri-Fernando/BuildingEdge-BMS-Lab) | Integração de fontes e observabilidade operacional |
| [SIGTP Smart City](https://github.com/Yuri-Fernando/SIGTP-Smart-City) | Dados sintéticos, indicadores e validação reproduzível |

---

## 🤖 Autor

**Yuri Fernando Dubbern**

Engenharia Elétrica · Ciência da Computação · Inteligência Artificial ·
Sistemas Embarcados · Projeto de Hardware · Pesquisa e Desenvolvimento

[LinkedIn](https://www.linkedin.com/in/yuridubbern) · [GitHub](https://github.com/Yuri-Fernando) · [Lattes](http://lattes.cnpq.br/7151392692642166) · [Linktree](https://linktr.ee/yuri.f.dubbern)

---

## Licença

MIT — ver [LICENSE](LICENSE).
