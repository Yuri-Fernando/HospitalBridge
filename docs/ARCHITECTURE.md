# HospitalBridge — Technical architecture and schema mapping

## Domain boundaries

**Inbound:** two strict demo-only fictional JSON contracts. **Processing:** source-specific adapter -> canonical encounter DTO -> deterministic tokenization -> FHIR R4-shaped objects -> SQL transaction. **Outbound:** tenant-scoped REST FHIR subset, jobs/quarantine/audit metadata, aggregate metrics and analytics file exports. No calls to clinical endpoints or hospital equipment.

```mermaid
flowchart LR
  subgraph Sources[External-ish demo boundary]
    A[ERP A sample] B[ERP B sample] S[Synthea Bundle]
  end
  S --> M[Synthetic-only restricted converter] --> A
  A --> G[FastAPI Auth Role Tenant]
  B --> G
  G --> V[Pydantic Strict Validation]
  V --> C[Canonical DTO + UTC]
  V -->|error| Q[Job quarantine metadata]
  C --> H[HMAC IDs]
  H --> F[FHIR R4 subset]
  F --> SQL[(SQLAlchemy Database)]
  G --> JOB[Idempotency key + batch job]
  JOB --> SQL
  SQL --> API[FHIR Read / Jobs / Audit / Dashboard]
  SQL --> EXP[Offline export]
  EXP --> SP[Optional PySpark]
```

## Persistence model

```mermaid
erDiagram
  INGESTION_JOBS ||--o{ QUARANTINE : rejected
  INGESTION_JOBS { string id PK string tenant string source string idempotency_key string fingerprint string status int received int resources_written string error_code }
  QUARANTINE { int id PK string tenant string job_id FK string error_code datetime created_at }
  FHIR_RESOURCES { string id PK string tenant string resource_type string source string patient_ref json payload datetime updated_at }
  AUDIT_EVENTS { int id PK string tenant string actor_role string action string target_type string target_id string outcome datetime at }
```

Data lineage is represented by `Resource.source` and `Job.source`. Individual resources currently do **not** store the emitting job ID; adding `Provenance` references and source versions is a prioritized improvement.

## Canonical field mapping

**ERP field names below are invented for the POC.** They do not represent Tasy or MV internal databases/APIs.

| Canonical DTO | ERP A (demo) | ERP B (demo) | FHIR resource.field | Transform |
|---|---|---|---|---|
| patient_external | `id_paciente` | `cd_pessoa` | `Patient.id` | HMAC keyed tenant+source+externalID |
| gender | `sexo` | `sexo` | `Patient.gender` | M,F,O,U -> male,female,other,unknown |
| encounter_external | `id_atendimento` | `nr_atendimento` | `Encounter.id` | HMAC keyed tenant+source+externalID |
| date | `dt_entrada` | `data_admissao` | `Encounter.period.start` | Reject dates without timezone; ISO -> UTC |
| encounter_class | `tipo_atendimento` | `tp_atendimento` | `Encounter.class.code` | AMB/EMER/IMP (subset) |
| encounter_status | `status_atendimento` | `situacao` | `Encounter.status` | finalizado/concluido -> finished; otherwise in-progress |
| icd10 | `cid_principal` | `codigo_diagnostico` | `Condition.code.coding` | ICD-10 label; **no terminology service validation** |
| observations | `observacoes[]` | `medidas[]` | `Observation` | LOINC-coded measurement, number, unit and timestamp |

`Patient` does not store name, birthdate, CPF, address or email. `Encounter` lacks real-world clinical context and cannot support medical decisions. HMAC pseudonyms are consistent for the same patient **within one tenant and one source**; cross-system person matching is intentionally NOT attempted.

## Resource ID strategy

```
HMAC_SHA256(secret, tenant + '|' + kind + '|' + source + '|' + external_id)
```

The first 28 hex characters are stored with a type prefix (`pat-`, `enc-`, `obs-`, `con-`). Each type includes a distinct `kind` namespace. **Secret rotation changes all computed IDs**; a key-versioning and migration strategy must be built before operational deployment.

## Transaction / idempotency strategy

1. Authenticate Bearer credential, resolve tenant and role from trusted server-side config.
2. Validate `source`, bounded batch, idempotency header and canonical JSON fingerprint.
3. Claim the unique `(tenant, source, HMAC(idempotency key))` in the transaction with `INSERT ... ON CONFLICT DO NOTHING`. Concurrent matching requests reuse the committed job and changed payloads return `409`.
4. Validate all records before resource writes. A rejected batch commits its quarantined job and audit metadata together.
5. Process resources in ID order to keep lock ordering consistent across overlapping PostgreSQL batches. Conditional upserts preserve tenant, source, resource type and patient identity as well as the encounter association of observations and conditions. Resource conflicts roll back the entire transaction.
6. Commit the job, audit and resource writes together. A storage failure rolls back and returns `503`, so the same key can be retried safely.
7. Filter all reads by the authenticated tenant.

The API checks the Alembic revision at startup. The initial migration creates an empty schema or adopts a compatible v0.1.0 schema in place. The summary uses one SQL statement for jobs and resource inventory, including accepted/quarantined records, write counts and distinct encounters by source.

## Quality checks already implemented

- Strict Pydantic source contract (`extra=forbid`), required fields, max batch and observations
- ISO dates must include timezone; conversion to UTC
- Basic LOINC syntax checking and numeric measure bounds (not full terminology semantics)
- Optional condition coded as ICD-10 system without vocabulary validation
- Duplicate request prevention and upsert behavior
- Invalid data rejected as a batch, no partial FHIR rows
- Role access, tenant isolation, safe 422 response, non-PHI quarantine metadata

## API scope / FHIR compatibility

Only the shapes and 4 resource types used in this POC are modeled. Search supports `patient`, `_count`, `_offset`; no `_include`, chaining, composite searches, `OperationOutcome` on errors, XML representation, conditional update, history, writes, subscriptions or server-side terminology operations. The `CapabilityStatement` advertises supported read/search interactions but **full FHIR validation is not provided**.

`Observation.valueQuantity` includes UCUM coding only for a small allowlist of known unit strings. Other free-form units are left as textual `unit` — another reason to validate upstream with official terminology tools.

## Source independence

Cross-domain data from CNES and SIH are not merged into synthetic patient encounters. CNES enrichment and SIH analytics can be added as independently sourced datasets. Do not invent patient-level joins from aggregate hospital datasets.
