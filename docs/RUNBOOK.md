# Operator runbook — demo-only

## Start/stop

```bash
python -m pip install -e '.[qa]'
python -m hospitalbridge.migrate
python -m uvicorn hospitalbridge.app:app --host 127.0.0.1 --port 8000
# Another terminal:
python scripts/seed_demo.py
# GET /healthz /docs /demo
```

For PostgreSQL, start with `docker compose up --build --wait` and stop with `docker compose down`. The migration service runs before the API. Check `docker compose logs migrate` if startup fails. The database volume persists between runs.

## Common issues

| Symptom | Likely cause | Recommended action |
|---|---|---|
| 401 | Missing/wrong token | Check bearer key; never paste credentials into public screenshots |
| 403 | Role cannot access route | Use appropriate demo role; do not expand role just for convenience |
| 409 | Changed JSON under the same key, or conflict with an existing resource's identity | Use a fresh key for a new batch or correct the source record |
| 413 | Ingest body larger than 1 MiB | Split the records into smaller batches |
| 503 | Storage failure during ingestion | Check storage and retry with the same idempotency key |
| 422 schema validation | Missing/extra field; bad date/timezone; unsupported code | Check mapping catalog, source contract, no actual patient data |
| 422 quarantined | Syntactically acceptable batch wrapper, invalid internal clinical record | Admin reviews `/api/v1/quarantine` and source sample *outside* the DB, then resubmit corrected batch with new key |
| 404 | Unknown job/resource/source | Check resource type and tenant, key, and ID |
| Browser dashboard empty | Database unseeded or wrong role | `python scripts/seed_demo.py` then reader key |
| Postgres connection failed | Container not healthy or password mismatch | Inspect Docker logs; never log credentials |
| PySpark missing | Optional library not installed | Skip Spark until optional env is ready; local CSV/NDJSON exports work |
| Synthea converter skipped records | Unsupported coding/reference/resource | Inspect restricted subset description; add tested support, do not silently manufacture semantics |

## Incident simulation

1. Submit `examples/erp_a.json`; verify response `completed` and `resources_written=9`.
2. Re-submit identical payload with same `Idempotency-Key`; confirm exact prior job returned.
3. Change a record but reuse the same key; verify HTTP 409 and no new clinical record.
4. Submit `examples/invalid_batch.json` with a different key; verify HTTP 422 `schema_or_semantic_validation_failed`.
5. Use admin key to read `/api/v1/quarantine`, no clinical raw data.
6. Validate reader cannot write and ingest account cannot read. Review `/api/v1/audit` as admin.
7. Export analytical files and verify they contain no raw `id_paciente`, `cd_pessoa`, names or addresses.

## Data lifecycle

- Demo SQLite (`hospitalbridge.db`) is ephemeral local data; remove only when no longer needed and after stopping API.
- Docker's named volume is removed only when running `docker compose down -v`; that is destructive.
- Run `python -m hospitalbridge.migrate --check` to check the configured database. For an older demo database, stop the API, back up the DB and run `python -m hospitalbridge.migrate`. The baseline revision preserves records in compatible v0.1.0 schemas and rejects drifted schemas.
