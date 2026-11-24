# Agent execution contract — HospitalBridge

This repository is a synthetic-only healthcare integration portfolio project. **Never** ingest real patient records, copy proprietary vendor schema, claim full FHIR or LGPD compliance, or claim Databricks/Tasy/MV integration without executed evidence.

## Before changing anything

Read `README.md`, `docs/ARCHITECTURE.md`, `docs/SECURITY_LGPD.md`, `docs/ROADMAP.md`, `docs/VALIDATION_REPORT.md`, and `CHANGELOG.md`. Inspect current code and tests rather than assuming the documentation is always accurate.

## Suggested implementation priority

`docs/ROADMAP.md` P0 items first: Postgres CI, migrations, concurrency-safe idempotency, raw input error sanitization and reconciliation. Then Synthea reference-data scale, versioned schema mappings and verified Databricks execution. Each milestone requires reproducible tests and a README status update.

## Required agent actions on every code change

1. Identify precise behavior change, input/output contract and threats.
2. Implement code using separation by domain (adapter/canonical/FHIR, persistence, auth, query, analytics).
3. Add positive, negative, privacy and tenant-isolation tests; use only synthetic fixtures.
4. Run tests or report exactly why a test was not run. Do not fabricate test/benchmark/CI success.
5. Record performance metrics only when measured, including environment and command.
6. Update relevant docs and changelog, including limitations and design tradeoffs.
7. Keep optional cloud/Databricks and vendor connectors disabled until authorized, verified and explicitly configured.

**Exact tests:** `pytest -q` and `pytest --cov=hospitalbridge --cov-report=term-missing`; code quality: `ruff check src tests scripts`; run locally: `python -m hospitalbridge.migrate` followed by `python -m uvicorn hospitalbridge.app:app --host 127.0.0.1 --port 8000`. On Windows use PowerShell venv activation or `python -m` commands.

## Security invariant

No name/CPF/address should be persisted through the adapter path. Patient IDs are tenant/source HMACs. Logs, errors and quarantine must never print a submitted record, even if the record is synthetic. Never use API keys from `.env.example` outside localhost; never commit real credentials.
