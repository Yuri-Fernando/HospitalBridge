# Threat model, LGPD boundary, privacy and safety

**Status: demonstrative security controls, NOT compliance certification.** All demo data are synthetically created examples. Real health data may be sensitive personal data under Brazilian LGPD. The POC must never be used as a clinical decision system or loaded with actual patient charts.

## Data minimization and pseudonymization

- Incoming demo data may include external synthetic identifiers; only derived HMAC tokens are stored in normalized FHIR resources.
- Patient `name`, `CPF`, address and DOB are not in fictional source contracts. Extra keys are forbidden and rejected.
- The HMAC token depends on secret, tenant, resource kind, ERP source and external id. Same identifier across unrelated organizations/sources produces different tokens.
- An HMAC pseudonym does not remove all privacy risk: clinical observations are sensitive in context and re-identification may be possible with external auxiliary information. Pseudonymized data stay within LGPD governance scope.
- Response validation errors are sanitized to avoid reflecting raw source values; rejected jobs store only source, counts, code and fingerprint, not original records.
- Audit events store role, tenant, action, record token or job UUID and timestamp. They do not store source payloads.
- `scripts/export_medallion.py` exports tokenized normalized data and job metadata only. Exported files still require access control and lifecycle management in any non-demo context.

## Authorization model (demo only)

| Role | POST ingest | FHIR read | Summary | Audit/quarantine |
|---|---|---|---|---|
| reader | No | Yes | Yes | No |
| ingest | Yes | No | No | No |
| admin | Yes | Yes | Yes | Yes |

The tenant is bound to the server-side credential and does **not** come from an untrusted `X-Tenant` HTTP header. Default demo credentials are intentionally not secure; do not run on public networks. For non-demo `HB_ENV`, explicit `HB_AUTH_KEYS_JSON` and a non-demo HMAC secret of at least 32 characters are required, but that alone does **not** make it production-ready.

## Threat inventory

| Risk | Existing mitigation | Missing control |
|---|---|---|
| Spoofed requests | Bearer token checked server-side; roles | Real IdP/OIDC, TLS, rotation, rate limit, scoped short-lived JWT |
| Cross-tenant read | Database query filters tenant | Formal authorization policy, automated external pentest, per-tenant encryption |
| Replay/dedup | Digest of idempotency key, source+tenant unique DB index, payload fingerprint | Shared gateway quotas and distributed replay policy |
| Source-schema poisoning | `extra=forbid`, bounds, basic terminology syntax | Official FHIR and terminology validation, schema version controls |
| Sensitive error reflection | Generic 422, schema-owned field paths, sanitized DB failures and quarantine codes | External proxy/observability redaction tests and policy enforcement |
| Data at rest | Excluded by gitignore | DB encryption/TDE, key management, retention and deletion workflow |
| Audit tampering | Append-only application convention | Append-only DB policy/immutable audit log, hash chain/retention, restricted access |
| Large payload DoS | 1 MiB body limit, max 100 records and 25 measures per record | Concurrency controls and rate quotas |
| SQL injection | SQLAlchemy structured queries | Security tests, least privilege database accounts |
| Small-cell analytics | Aggregate counts | Suppression thresholds and purpose-bound views |
| Unauthorized clinical use | Synthetic-only README/use restriction | Legal oversight and technical environment control before any real use |
| Identity conflicts | Source+tenant scoped tokens | Explicit master patient index and conflict resolution, privacy review |
| Timestamp errors | Reject naive datetimes | Domain-specific time handling/DST controls and event provenance |

## Operational policy for real datasets (future, not implemented)

Before processing any real hospital records, require: formal role/legal basis with controller and processor, informed purpose and data minimization, DPO/legal review, contracts and vendor approval, encryption in transit and at rest, structured retention and deletion, breach response, OIDC and separate customer identities, offline backups with controlled access, per-resource RBAC, immutable audit, security testing, and RIPD/DPIA when applicable. Never publish identifiers, API credentials, private docs or source schema extracted without authorization.

## Compliance sources

- [Brazilian LGPD — Lei 13.709/2018](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709.htm)
- [Ministério da Saúde — LGPD](https://www.gov.br/saude/pt-br/acesso-a-informacao/lgpd)
- [ANPD](https://www.gov.br/anpd/pt-br)
- [Guia de boas práticas LGPD — gov.br](https://www.gov.br/governodigitalseguro/pt-br/privacidade-e-seguranca/guias/guia_lgpd.pdf)
