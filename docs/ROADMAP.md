# HospitalBridge — Evolution plan (MVP -> production-grade integration platform)

**Baseline:** v0.1.0, synthetic-data POC. **Target audiences:** healthcare API developer, hospital IT, integration engineering, data engineering/Databricks, QA/security. This is an engineering plan with acceptance gates, not a claim of hospital readiness. Timeline is relative development effort, not a promise of delivery.

## v0.2.0 progress

- P0 implements the Alembic baseline, concurrent idempotency on SQLite and PostgreSQL, transactional rollback, request/error limits and source reconciliation.
- The current checks and remaining validation gates are tracked in [the validation report](VALIDATION_REPORT.md). The sprint descriptions below preserve the broader development plan.

## North-star technical outcome

Given authorized hospital adapters, the platform reliably receives a record, performs explicit source-to-canonical mappings, validates relevant terminology, reconciles identities per hospital, persists traceable clinical/administrative resources, exposes approved data sets through controlled APIs, and produces quality/audit metrics without leaking identifiable health data.

## Priorities in order (avoid building the entire cloud platform first)

| Priority | Epic | Why | Acceptance gate |
|---|---|---|---|
| P0 | Correctness, security baseline, reproducibility | Existing demo is not production hardened | Concurrent replay, no secret default, migration & CI pass |
| P0 | Real Synthea fixture validation | Demonstrates honest interoperability | >=100 synthetic encounters processed; documented rejection/skip counts |
| P1 | Versioned mapping engine + contract drift | Keeps ERP changes traceable across adapter versions | Diff reports on field/schema drift; backward-compatible adapter versions |
| P1 | End-to-end data reconciliation | Integration operations need measurable completeness | Patient/encounter/obs source vs target counts match accepted records |
| P1 | PostgreSQL transaction/outbox + worker | Durable delivery and observability | Chaos restart + retry without duplicate resources |
| P1 | Standard FHIR validation | Protect data semantics | Official FHIR validator checks supported profiles; reproducible validation suite |
| P2 | Databricks/Delta Lake actual execution | Verifies portability of the analytics pipeline | Bronze/Silver/Gold saved as Delta; tests/evidence in workspace |
| P2 | CNES/SIH independent ingestion | Brazilian healthcare context | Provenance, official schema lineage and no false patient-level joins |
| P2 | Professional auth and audit | LGPD and partner security | OIDC scopes, tenancy, immutable event chain, retention policy tested |
| P3 | Pilot hospital adapter (authorized only) | Validates a supported integration under realistic operating constraints | Approved docs, legal agreements, technical homologation, acceptance sign-off |
| P4 | OCR/ML/agent features | Differentiator, not first deliverable | Human-in-the-loop; no unsupervised clinical decisions |

## Sprint 0: Harden the existing demo (P0)

**Scope**

1. Replace `Base.metadata.create_all` with Alembic schema migrations and strict version checks. Keep sample SQLite for tests; use PostgreSQL for integration tests.
2. Implement concurrency-safe idempotency (`ON CONFLICT`/row locks) so two identical parallel requests produce one committed job, never a 500.
3. Add explicit rollback tests for DB failures, duplicate encounter conflicts, process restart mid-batch and malformed JSON; test 400/409/422 consistently.
4. Audit all request/response/logging paths for PHI/PII leakage, including proxy access logs, trace sampling and exception paths; redact sensitive metadata.
5. Move secrets to a real secret manager in non-demo environments; require TLS, scoped API gateway authentication and short-lived tokens. No public fixed demo keys.
6. Add an explicit `demo_only` safeguard: reject unexpected production deployment and add a warning in payload/health metadata. Document encrypted storage requirements.
7. Add rate limiting, size limits, source IP allowlist where appropriate, DB connection pool limits and structured telemetry.
8. Validate Docker compose, production-style Postgres test, Ruff, dependency lock/SBOM and GitHub Actions from an actual hosted runner.
9. Add contract/API security tests (OWASP API Top 10 relevant cases, authorization matrix, injection probes, malicious JSON, payload sizes).

**DoD:** unit+integration suite green on Linux/Windows, PostgreSQL smoke tests, repeatable migration up/down, concurrent idempotency test, red-team payload redaction tests, passing CI artifact, no known critical findings.

## Sprint 1: Dataset realism and clinical data quality (P0–P1)

**Scope**

1. Pin an official Synthea release or build from source, record source/version/seed; produce deterministic synthetic patients in FHIR R4.
2. Extend the restricted converter to handle canonical references (`urn:uuid`, URL, relative ID), paged bundles, duplicate references, timezone-normalization failures and accepted/skipped resource counts.
3. Add structured parser output: `converted`, `skipped_by_reason`, `unsupported_resource_types`, `validation_errors`, `dataset_sha256` (no names or addresses).
4. Add official terminology services/test fixtures for ICD-10, LOINC, SNOMED CT, UCUM; check licensing and regional code sets.
5. Explicitly version clinical resource constraints; use US Core only where applicable, and Brazilian RNDS guidance only where data/use case actually fit.
6. Build **data quality dashboard**: valid/invalid ratio, completeness per field, duplicates, out-of-range events, freshness, source-specific failures and schema-drift alerts.
7. Implement patient-link reconciliation within source: repeat encounters for same patient, encounter-to-patient immutability, charting of conflicting source IDs.

**DoD:** >=100 source-generated synthetic encounters (not hand-crafted fixtures) handled, source-to-target counts reconciled, all dropped records categorized, FHIR validator reports stored with release.

## Sprint 2: Versioned ERP adapter and partner onboarding (P1)

**Scope**

1. Introduce `Adapter` protocol with `parse`, `validate`, `transform`, `report_source_quality`, `version`, `get_capabilities`.
2. Define source mapping in versioned YAML/JSON Schemas with unit-tested deterministic transformers. Treat mapping configs as code with PR approvals.
3. Mapping UI/CLI: compare source sample fields to canonical fields, detect new/missing columns, generated Markdown mapping contract, dry-run validation.
4. Partner onboarding workflow: endpoint, protocol, auth method, token scopes, data catalog, transport mode, rate limits, timezone convention, privacy classification, responsible party, homologation gates.
5. Protocol options (only after requirements): REST JSON, HL7 v2 ADT, FHIR REST/Bulk Data, CSV/SFTP, enterprise service bus; no speculative support for vendor proprietary APIs.
6. Add endpoint version negotiation, ETags/update semantics, change feed/CDC strategy and mapping rollback.
7. Introduce source-specific test doubles from **authorized** specifications, never copied proprietary vendor structures without permission.

**DoD:** contract tests for 2 fictional adapters and >=1 openly specified standard transport, versioned field catalog, schema-drift regression suite and documented onboarding runbook.

## Sprint 3: Reliable integration operations (P1)

**Scope**

1. Transactional outbox in PostgreSQL, worker using Celery/RQ/Arq or cloud queue; async delivery and deduplication.
2. DLQ with *encrypted, access-controlled* replay context only if allowed by data policy; otherwise tokenized incident references and approved source re-fetch.
3. At-least-once processing plus idempotent consumers. Explicitly avoid claiming exactly-once distributed guarantees.
4. Retry backoff+jitter, max attempts, permanent/transient classification, cancellation, quarantine queue and human approval for replay.
5. OpenTelemetry tracing with no clinical payload; Prometheus latency/error/throughput by connector and partner; Grafana ops dashboards.
6. Data reconciliation by source batch and patient encounter count; audit correlation IDs; error budget SLOs agreed with partner.
7. Synthetic chaos drills: Postgres restart, timeouts, event duplication, resource schema mismatch, rejected authentication, queue interruption.

**DoD:** >10k synthetic messages processed deterministically (not a promised throughput target), recorded P50/P95/P99 and failure-rate distributions, restart/replay tests, no accidental duplicate clinical resources.

## Sprint 4: FHIR and privacy/security maturity (P1–P2)

**FHIR**

- Use official HAPI FHIR Validator or equivalent official reference validator for resource/profile conformance; publish separate test results.
- Add Organization, Location, Procedure, MedicationRequest, DiagnosticReport as the real integration use cases demand.
- Implement OperationOutcome for FHIR-specific errors, pagination links, search parameters, `_include` only if needed, and consistent content type `application/fhir+json`.
- Preserve provenance: Source dataset ID, adapter version, job ID, transformation version, time, code-system version, de-identified source reference and optional FHIR `Provenance`.
- Distinguish clinical semantics from source labels; avoid silently translating between ICD/SNOMED/LOINC codes.

**Security/LGPD**

- Formalize purpose, controller/processor obligations, legal basis, access requests and retention/deletion policies with qualified legal counsel and DPO.
- Enforce encryption at rest and transit, secret rotation with stable pseudonym namespace migrations, key segregation per partner, and access logging with tamper-evidence.
- Configure OIDC (Keycloak/Cognito/Entra ID) for MFA/workforce or machine-to-machine auth, resource- and tenant-specific permissions.
- Perform threat model, privacy impact assessment (RIPD if applicable), penetration test and security incident runbook.
- Ensure public dashboards use only properly scoped aggregates with cell-suppression thresholds for small populations.

**DoD:** validated profiles, auditable lineage, least-privilege integration tests, DPO/security sign-off on any real dataset flow.

## Sprint 5: Databricks and Brazilian healthcare analytics (P2)

**Data platform**

1. Export tokenized source events as Bronze with schema, data quality metrics, ingestion date, file hashes and connector version. No uncontrolled raw PHI landings.
2. Use Delta tables + change data feed as appropriate, Unity Catalog privileges/lineage, separate dev/stage/prod catalogs, and parameterized jobs.
3. Silver: schema-validated typed tables for Encounter/Observation/Condition, deduplication keys, explicit null handling, temporal validation, patient linkage.
4. Gold: encounter volume by institution/day/type; data ingestion SLOs; percentage of records rejected; source-level anomalies; small-cell suppression where needed.
5. Test with Spark (local + Databricks) and compare against independent SQL aggregate oracle from PostgreSQL.
6. Document cost profile and storage retention, with no assumption that Databricks Free Edition is equivalent to production.

**Brazilian data**

- CNES: download authorized current published layouts and codebooks; add establishment dimension without inferring patient ID matches.
- SIH/SUS: build separate analytics pipeline for official publication granularity (admissions/procedures and approved financial quantities as available by layout/date); mark lag and methodology.
- Maintain source provenance and reference dates; do not call synthetic patient records actual SUS admissions.

**DoD:** executed notebooks/jobs, Delta table snapshots and reproducible metrics, independently reconciled aggregates, documented source data licensing and lineage.

## Sprint 6: Authorized integration pilot (P3)

**Non-negotiable prerequisites:** hospital/vendor permission; approved API documentation or contractual integration interface; security policies, DPIA/RIPD decision, purpose, legal basis, confidentiality and incident/retention agreements. Never reverse engineer unauthorized production systems or collect patient data for this synthetic-only project.

- First integrate only **test/sandbox data** issued by the hospital or vendor.
- Validate field mapping jointly with hospital IT, data stewards and clinical coders.
- Implement partner-specific identity resolution inside hospital identity boundary, not a global patient graph.
- Establish change-management: version windows, rollback, down-time policies and mapping approvals.
- Conduct joint homologation: sampling, reconciliation, false positive/negative mapping review, availability/fault injection, audit logs and signed acceptance.
- Only after clearance, transition to appropriately protected production environment with monitoring and escalation.

**DoD:** approved mapping document, technical test evidence, written acceptance. No PHI in public GitHub.

## Sprint 7: Optional advanced modules (P4 — only after integration maturity)

1. **OCR document intake:** incorporate [OCR](https://github.com/Yuri-Fernando/OCR) for synthetic PDF/medical paperwork ingestion; verification is mandatory and derived fields never trusted as clinical fact without human review.
2. **Mapping suggestion engine:** use metadata only to propose field matches with LLM/embeddings; evaluate precision/recall and abstention, require human approval before deployment.
3. **Data quality anomaly detector:** shift scores, statistical rule failures, drift dashboards on ingestion metadata; no medical diagnoses.
4. **Multi-cloud portability:** reuse [AWS-Project](https://github.com/Yuri-Fernando/AWS-Project) for IaC/EKS only after portable local service has stable SLOs.
5. **Reusable QA core:** integrate contract tests, negative cases, SQL assertions and API performance with shared QA assets once their interfaces and fixtures are available.

## Delivery milestones and verification evidence

| Milestone | Demonstrable artifact | Evidence |
|---|---|---|
| MVP (now) | FastAPI, two fictional adapters, 4 FHIR resource types, DB, tests, synthetic demo | Test report, OpenAPI, live local demo |
| M1 | Concurrent-safe retry, Postgres CI, privacy hardening | Integration/chaos test results |
| M2 | Synthea >=100 cases + versioned mappings | Dataset generator manifest, acceptance report |
| M3 | FHIR official validation + operator dashboard | Official validation output, issue log |
| M4 | Actual Databricks Delta job | Job run ID, lineage and reconciled SQL counts |
| M5 | Optional authorized hospital sandbox | Sanitized verification evidence; no private artifacts published |

## Effort estimate (engineering guess, not a schedule commitment)

For one experienced engineer part-time: MVP hardening ~1–2 focused weeks; Synthea/clinical mappings ~1–2 weeks; reliable workers/ops ~2–3 weeks; Databricks evidence ~1–2 weeks. Hospital pilot timing depends overwhelmingly on approval, documentation, access, security and stakeholders. **Do not trade verification for a long feature checklist.**
