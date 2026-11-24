# Changelog

## Unreleased

- Made the Ruff rules explicit across runners and updated the GitHub Actions runtime.

## v0.2.0

- Organized the executable project at the repository root and documented the architecture, local demo and verification evidence.
- Added Alembic schema management and compatible v0.1.0 database adoption.
- Added atomic concurrent ingest claims and identity-preserving upserts on SQLite and PostgreSQL.
- Added ingest body limits and sanitized validation and storage errors.
- Added source reconciliation to the summary and dashboard, and snapshot reads to analytics exports.
- Aligned local, Docker and CI workflows on Python 3.10 and added PostgreSQL regression coverage.

## v0.1.0 — 2026-11-23

- Implemented fictional ERP A and ERP B strict source adapters, canonical DTO, 4 FHIR R4-shaped resources.
- Added role-based API credentials with tenant-scoped authorization, HMAC id tokens, idempotency key digest, bounded batches and UTC conversion.
- Added SQLAlchemy resource/job/quarantine/audit persistence, all-or-nothing batch validation, generic error responses, FHIR subset read/search, aggregate analytics and static demo dashboard.
- Added optional offline Synthea converter, metadata-first bronze/normalized silver/gold export and optional PySpark job.
- Added Docker+PostgreSQL Compose, CI workflow declaration, Postman sample collection, k6 load script, synthetic fixtures, tests and detailed docs/roadmap.
- No real Tasy/MV, Databricks workspace, Postgres container or external hospital integrations performed.
