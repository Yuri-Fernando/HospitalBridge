"""Baseline for fresh databases and v0.1.0 databases created by SQLAlchemy."""
import sqlalchemy as sa
from alembic import op
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext

revision = "0001"
down_revision = None


def baseline():
    metadata = sa.MetaData()
    sa.Table(
        "fhir_resources", metadata,
        sa.Column("id", sa.String(80), primary_key=True),
        sa.Column("tenant", sa.String(80), nullable=False, index=True),
        sa.Column("resource_type", sa.String(32), nullable=False, index=True),
        sa.Column("source", sa.String(20), nullable=False, index=True),
        sa.Column("patient_ref", sa.String(80), index=True),
        sa.Column("payload", sa.JSON, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    sa.Table(
        "ingestion_jobs", metadata,
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column("tenant", sa.String(80), nullable=False, index=True),
        sa.Column("source", sa.String(20), nullable=False),
        sa.Column("idempotency_key", sa.String(120), nullable=False),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("received", sa.Integer, nullable=False),
        sa.Column("resources_written", sa.Integer, nullable=False),
        sa.Column("error_code", sa.String(100)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("tenant", "source", "idempotency_key"),
    )
    sa.Table(
        "audit_events", metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("tenant", sa.String(80), nullable=False, index=True),
        sa.Column("actor_role", sa.String(20), nullable=False),
        sa.Column("action", sa.String(40), nullable=False),
        sa.Column("target_type", sa.String(40), nullable=False),
        sa.Column("target_id", sa.String(80), nullable=False),
        sa.Column("outcome", sa.String(30), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
    )
    sa.Table(
        "quarantine", metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("tenant", sa.String(80), nullable=False, index=True),
        sa.Column("job_id", sa.String(40), sa.ForeignKey("ingestion_jobs.id"),
                  nullable=False, index=True),
        sa.Column("error_code", sa.String(100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    return metadata


def upgrade():
    connection = op.get_bind()
    inspector = sa.inspect(connection)
    metadata = baseline()
    expected = set(metadata.tables)
    existing = expected.intersection(inspector.get_table_names())
    if not existing:
        metadata.create_all(connection)
        return

    # Check only HospitalBridge objects. Alembic ignores unnamed constraints in
    # some dialects, so confirm the ingest uniqueness and primary keys explicitly.
    context = MigrationContext.configure(connection, opts={
        "include_name": lambda name, type_, _: type_ != "table" or name in expected,
    })
    if existing != expected or compare_metadata(context, metadata):
        raise RuntimeError("Legacy HospitalBridge schema differs from v0.1.0.")
    job_unique = inspector.get_unique_constraints("ingestion_jobs")
    if not any(item["column_names"] == ["tenant", "source", "idempotency_key"]
               for item in job_unique):
        raise RuntimeError("Legacy HospitalBridge schema lacks the ingest uniqueness constraint.")
    if any(inspector.get_pk_constraint(name)["constrained_columns"] != ["id"]
           for name in expected):
        raise RuntimeError("Legacy HospitalBridge schema has an unexpected primary key.")


def downgrade():
    baseline().drop_all(op.get_bind())
