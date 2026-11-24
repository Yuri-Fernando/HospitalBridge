# Test matrix and verifiability

See [the v0.2.0 validation report](VALIDATION_REPORT.md) for commands, executed environments and results.

| Category | Verification performed | Example |
|---|---|---|
| Authentication | Valid and invalid bearer tokens, missing credential | 401 |
| Authorization | Read-only role cannot ingest; ingest role cannot read; admin access | 403 / 200 |
| Tenant isolation | Two tenants with matching fictional source identifiers get disjoint HMAC IDs | no cross-tenant reads |
| Ingestion | Two ERP contract shapes, batch bounds and timezone normalization | 9+6 resource writes |
| Schema drift | Unknown fields, malformed LOINC, invalid class, naive timestamp | 422, no partial write |
| Retry | Concurrent identical replays and changed payload under a shared key | one job / 409 |
| Migrations | Fresh database, compatible v0.1.0 schema, drift detection and restart replay | applied revision and preserved rows |
| Rollback | Storage error after a partial write and competing resource updates | no partial data, retry with the same key |
| Clinical relation | Cross-patient overwrites and conflicting observation encounter references rejected | 409, no partial resources |
| Privacy | No raw source identifier persisted, idempotency key stored as HMAC, error reflection sanitized | safe output and DB check |
| FHIR subset | 4 resource types, read/search, correct reference shapes and pagination | bounded searchset |
| Monitoring | Job status, admin audit, quarantine and per-source reconciliation | separate accepted records, writes and distinct encounters |
| Analytics | Offline local bronze/silver/gold export | 755 distinct rows scale demo |
| Reproducibility | Deterministic generator and miniature FHIR Synthea-style bundle | stable output |
| Configuration | Non-demo requires configured secret and credentials | fail closed |
| Actual HTTP | `uvicorn` + `urllib`/`curl` from localhost | real TCP network traffic |

Distributed concurrency under load, official FHIR validation, k6 benchmarks, source-generated Synthea datasets, hosted CI, Databricks and authorized hospital integrations are tracked in [the roadmap](ROADMAP.md).
