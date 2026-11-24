"""Atomic batch claims and identity-preserving resource writes."""
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from .database import Job, Resource, utcnow

INSERT = {"sqlite": sqlite_insert, "postgresql": postgres_insert}


def claim_job(db: Session, *, job_id: str, tenant: str, source: str,
              key: str, fingerprint: str, received: int) -> tuple[Job, bool]:
    table = Job.__table__
    statement = INSERT[db.bind.dialect.name](table).values(
        id=job_id, tenant=tenant, source=source, idempotency_key=key,
        fingerprint=fingerprint, received=received, status="processing",
    )
    db.execute(statement.on_conflict_do_nothing(
        index_elements=[table.c.tenant, table.c.source, table.c.idempotency_key],
    ))
    # On PostgreSQL the competing INSERT waits for the owner to commit or roll
    # back. A new SELECT sees the committed job under READ COMMITTED.
    job = db.scalars(select(Job).where(
        Job.tenant == tenant, Job.source == source, Job.idempotency_key == key,
    )).one()
    return job, job.id == job_id


def upsert_resource(db: Session, *, tenant: str, source: str, resource_type: str,
                    payload: dict, patient_id: str) -> bool:
    table = Resource.__table__
    statement = INSERT[db.bind.dialect.name](table).values(
        id=payload["id"], tenant=tenant, source=source, resource_type=resource_type,
        patient_ref=patient_id, payload=payload,
    )
    identity = (
        (table.c.tenant == tenant) & (table.c.source == source)
        & (table.c.resource_type == resource_type) & (table.c.patient_ref == patient_id)
    )
    if "encounter" in payload:
        # Keep existing tokens stable while rejecting ambiguous composite source IDs.
        reference = table.c.payload["encounter"]["reference"].as_string()
        identity = identity & (reference == payload["encounter"]["reference"])
    upsert = statement.on_conflict_do_update(
        index_elements=[table.c.id],
        set_={"payload": statement.excluded.payload, "updated_at": utcnow()},
        where=identity,
    )
    if db.bind.dialect.name == "postgresql":
        return db.execute(upsert.returning(table.c.id)).scalar_one_or_none() is not None
    return db.execute(upsert).rowcount == 1
