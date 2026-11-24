"""HospitalBridge: an intentionally bounded, synthetic-only interoperability API."""
import hashlib
import hmac
import json
import logging
import re
import uuid
from collections import Counter, defaultdict
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import ValidationError
from fastapi.exceptions import RequestValidationError
from sqlalchemy import func, literal, select, union_all
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .config import Principal, get_secret, load_auth_keys
from .database import Audit, Job, Quarantine, Resource, make_engine, session_factory
from .ingestion_store import claim_job, upsert_resource
from .migrate import require_current_schema
from .request_limits import IngestBodyLimit
from .schemas import Batch, IngestResult
from .security import bearer, get_principal, lookup_principal, require
from .transform import canonical, resources

log = logging.getLogger(__name__)
SOURCES = {"erp_a", "erp_b"}
TYPES = {"Patient", "Encounter", "Observation", "Condition"}
KEY_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{7,119}$")


def create_app(db_url: str | None = None, secret: str | None = None,
               auth_keys: dict[str, Principal] | None = None) -> FastAPI:
    key_map = load_auth_keys() if auth_keys is None else auth_keys
    hmac_secret = secret or get_secret()
    engine = make_engine(db_url)
    sessions = session_factory(engine)

    @asynccontextmanager
    async def lifespan(_app):
        try:
            require_current_schema(engine)
            yield
        finally:
            engine.dispose()

    app = FastAPI(title="HospitalBridge API", version="0.2.0", lifespan=lifespan,
                  description="Synthetic-only hospital data integration POC; partial FHIR R4 API.")
    app.add_middleware(IngestBodyLimit)
    app.state.engine = engine

    @app.exception_handler(RequestValidationError)
    async def sanitized_validation_error(request: Request, exc: RequestValidationError):
        # Default FastAPI validation errors may echo sensitive submitted values.
        fields = []
        for error in exc.errors()[:10]:
            location = error.get("loc", ())
            if error["type"] == "extra_forbidden":
                location = location[:-1]
            fields.append(".".join(str(part) for part in location))
        return JSONResponse(status_code=422, content={"error_code": "request_validation_failed",
                                                      "fields": fields})

    def db_session():
        with sessions() as db:
            yield db

    async def resolve_principal(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
        return lookup_principal(credentials, key_map)

    app.dependency_overrides[get_principal] = resolve_principal
    DB = Annotated[Session, Depends(db_session)]
    Reader = Annotated[Principal, Depends(require("reader"))]
    Ingestor = Annotated[Principal, Depends(require("ingest"))]
    Admin = Annotated[Principal, Depends(require("admin"))]

    def audit(db: Session, p: Principal, action: str, target: str, tid: str, outcome="ok"):
        db.add(Audit(tenant=p.tenant, actor_role=p.role, action=action,
                     target_type=target, target_id=tid, outcome=outcome))

    def job_out(job: Job) -> dict:
        return IngestResult(job_id=job.id, status=job.status, received=job.received,
                            resources_written=job.resources_written, error_code=job.error_code).model_dump()

    @app.get("/healthz", tags=["Operational"])
    def health():
        return {"status": "ok", "mode": "synthetic-poc", "version": "0.2.0"}

    @app.post("/api/v1/ingest/{source}", response_model=IngestResult, tags=["Integration"])
    def ingest(source: str, batch: Batch, db: DB, principal: Ingestor,
               idempotency_key: str = Header(..., alias="Idempotency-Key")):
        if source not in SOURCES:
            raise HTTPException(404, "Unknown source")
        if not KEY_PATTERN.fullmatch(idempotency_key):
            raise HTTPException(400, "Invalid Idempotency-Key format")
        canonical_body = json.dumps(batch.model_dump(mode="json"), sort_keys=True,
                                    ensure_ascii=False, separators=(",", ":"))
        try:
            fingerprint = hashlib.sha256(canonical_body.encode()).hexdigest()
        except UnicodeError:
            raise HTTPException(422, "Invalid Unicode in batch") from None
        # Hash caller-supplied idempotency keys to avoid persisting external identifiers.
        persisted_key = hmac.new(hmac_secret.encode(),
                                 f"{principal.tenant}|{source}|{idempotency_key}".encode(),
                                 hashlib.sha256).hexdigest()
        try:
            job, is_new = claim_job(
                db, job_id=str(uuid.uuid4()), tenant=principal.tenant, source=source,
                key=persisted_key, fingerprint=fingerprint, received=len(batch.records),
            )
            if not is_new:
                if job.fingerprint != fingerprint:
                    raise HTTPException(409, "Idempotency key reused with different payload")
                if job.status != "completed":
                    raise HTTPException(422, detail={
                        "error_code": job.error_code, "job_id": job.id,
                    })
                return job_out(job)

            try:
                staged = []
                for item in batch.records:
                    entity = canonical(source, item)
                    staged.extend(resources(source, principal.tenant, entity, hmac_secret))
            except (ValidationError, ValueError, TypeError, OverflowError):
                job.status = "quarantined"
                job.error_code = "schema_or_semantic_validation_failed"
                db.add(Quarantine(
                    tenant=principal.tenant, job_id=job.id, error_code=job.error_code,
                ))
                audit(db, principal, "ingest", source, job.id, "rejected")
                db.commit()
                raise HTTPException(422, detail={
                    "error_code": job.error_code, "job_id": job.id,
                }) from None

            # Use the same lock order across batches. Repeated IDs retain input order.
            for resource_type, payload, patient_id in sorted(
                staged, key=lambda resource: resource[1]["id"],
            ):
                if not upsert_resource(
                    db, tenant=principal.tenant, source=source, resource_type=resource_type,
                    payload=payload, patient_id=patient_id,
                ):
                    raise HTTPException(409, "Resource collision")
            job.status = "completed"
            job.resources_written = len(staged)
            audit(db, principal, "ingest", source, job.id)
            db.commit()
        except HTTPException:
            db.rollback()
            raise
        except SQLAlchemyError:
            db.rollback()
            log.error("Storage error during ingestion source=%s", source)
            raise HTTPException(503, "Storage unavailable") from None
        return job_out(job)

    @app.get("/api/v1/jobs/{job_id}", tags=["Operational"])
    def get_job(job_id: str, db: DB, principal: Reader):
        job = db.scalar(select(Job).where(Job.id == job_id, Job.tenant == principal.tenant))
        if not job:
            raise HTTPException(404, "Job not found")
        return job_out(job)

    @app.get("/api/v1/quarantine", tags=["Operational"])
    def get_quarantine(db: DB, principal: Admin, limit: int = Query(50, ge=1, le=200)):
        rows = db.scalars(select(Quarantine).where(Quarantine.tenant == principal.tenant)
                          .order_by(Quarantine.id.desc()).limit(limit)).all()
        return [{"job_id": r.job_id, "error_code": r.error_code,
                 "created_at": r.created_at.isoformat()} for r in rows]

    @app.get("/api/v1/audit", tags=["Operational"])
    def get_audit(db: DB, principal: Admin, limit: int = Query(100, ge=1, le=500)):
        rows = db.scalars(select(Audit).where(Audit.tenant == principal.tenant)
                          .order_by(Audit.id.desc()).limit(limit)).all()
        return [{"action": x.action, "role": x.actor_role,
                 "target_type": x.target_type, "target_id": x.target_id,
                 "outcome": x.outcome, "at": x.at.isoformat()} for x in rows]

    @app.get("/fhir/metadata", tags=["FHIR"])
    def fhir_metadata(principal: Reader):
        return {"resourceType": "CapabilityStatement", "status": "active",
                "date": "2026-11-23", "kind": "instance", "fhirVersion": "4.0.1",
                "format": ["json"], "rest": [{"mode": "server", "resource": [
                    {"type": t, "interaction": [{"code": "read"}, {"code": "search-type"}]}
                    for t in sorted(TYPES)]}]}

    @app.get("/fhir/{resource_type}/{resource_id}", tags=["FHIR"])
    def fhir_read(resource_type: str, resource_id: str, db: DB, principal: Reader):
        if resource_type not in TYPES:
            raise HTTPException(404, "Resource type not supported")
        res = db.scalar(select(Resource).where(Resource.id == resource_id,
                        Resource.resource_type == resource_type,
                        Resource.tenant == principal.tenant))
        if res is None:
            raise HTTPException(404, "Resource not found")
        audit(db, principal, "fhir.read", resource_type, resource_id)
        db.commit()
        return res.payload

    @app.get("/fhir/{resource_type}", tags=["FHIR"])
    def fhir_search(resource_type: str, db: DB, principal: Reader,
                    patient: str | None = None, _count: int = Query(20, ge=1, le=100),
                    _offset: int = Query(0, ge=0, le=100000)):
        if resource_type not in TYPES:
            raise HTTPException(404, "Resource type not supported")
        query = select(Resource).where(Resource.tenant == principal.tenant,
                                        Resource.resource_type == resource_type)
        if patient:
            patient_id = patient.removeprefix("Patient/")
            if resource_type == "Patient":
                query = query.where(Resource.id == patient_id)
            else:
                query = query.where(Resource.patient_ref == patient_id)
        total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
        results = db.scalars(query.order_by(Resource.id).offset(_offset).limit(_count)).all()
        return {"resourceType": "Bundle", "type": "searchset", "total": total,
                "entry": [{"resource": r.payload} for r in results]}

    @app.get("/api/v1/analytics/summary", tags=["Analytics"])
    def analytics_summary(db: DB, principal: Reader):
        resource_rows = (
            select(Resource.source, literal("resource"), Resource.resource_type,
                   func.count(), literal(0), literal(0))
            .where(Resource.tenant == principal.tenant)
            .group_by(Resource.source, Resource.resource_type)
        )
        job_rows = (
            select(Job.source, literal("job"), Job.status, func.count(),
                   func.sum(Job.received), func.sum(Job.resources_written))
            .where(Job.tenant == principal.tenant)
            .group_by(Job.source, Job.status)
        )
        inventory = Counter()
        jobs = Counter()
        completed_jobs = {}
        reconciliation = defaultdict(lambda: {
            "accepted_records": 0, "quarantined_records": 0,
            "resource_writes": 0, "distinct_encounters": 0,
        })
        # One statement keeps both inventories on the same database snapshot.
        for source, kind, label, count, received, writes in db.execute(
            union_all(resource_rows, job_rows),
        ):
            if kind == "resource":
                inventory[label] += count
                if label == "Encounter":
                    reconciliation[source]["distinct_encounters"] = count
                continue
            jobs[label] += count
            if label == "completed":
                completed_jobs[source] = count
                reconciliation[source]["accepted_records"] = received
                reconciliation[source]["resource_writes"] = writes
            elif label == "quarantined":
                reconciliation[source]["quarantined_records"] = received
        audit(db, principal, "analytics.read", "summary", "aggregate")
        db.commit()
        return {"tenant": principal.tenant,
                "resources": dict(inventory), "jobs": dict(jobs),
                "completed_jobs_by_source": completed_jobs,
                "reconciliation_by_source": dict(reconciliation),
                "note": "Synthetic dataset. Counts do not correspond to real hospital volumes."}

    @app.get("/api/v1/catalog/mappings", tags=["Documentation"])
    def mappings(principal: Reader):
        from .mapping_catalog import MAPPINGS
        return {"disclaimer": "Fictional demo contracts; NOT vendor Tasy/MV schemas.",
                "mappings": MAPPINGS}

    @app.get("/demo", include_in_schema=False)
    def demo_page():
        return FileResponse(Path(__file__).parent / "static" / "dashboard.html",
                            media_type="text/html")

    return app


app = create_app()
