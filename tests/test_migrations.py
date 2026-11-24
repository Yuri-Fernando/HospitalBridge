import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import inspect, text

from conftest import KEYS, head
from hospitalbridge.app import create_app
from hospitalbridge.database import Base, Job, make_engine, session_factory
from hospitalbridge.migrate import migration_config, require_current_schema, upgrade_database


def test_migration_lifecycle_and_replay_after_restart(db_url, erp_a):
    engine = make_engine(db_url)
    try:
        with pytest.raises(RuntimeError, match="out of date"):
            require_current_schema(engine)
        with pytest.raises(RuntimeError, match="out of date"):
            with TestClient(create_app(db_url=db_url, auth_keys=KEYS)):
                pass
        upgrade_database(engine)
        require_current_schema(engine)
        with TestClient(create_app(db_url=db_url, auth_keys=KEYS)) as first:
            accepted = first.post("/api/v1/ingest/erp_a", json=erp_a, headers=head())
        assert accepted.status_code == 200
        with TestClient(create_app(db_url=db_url, auth_keys=KEYS)) as restarted:
            replay = restarted.post("/api/v1/ingest/erp_a", json=erp_a, headers=head())
        assert replay.json() == accepted.json()
        config = migration_config()
        with engine.connect() as connection:
            config.attributes["connection"] = connection
            command.downgrade(config, "base")
        assert not (set(inspect(engine).get_table_names()) & set(Base.metadata.tables))
        upgrade_database(engine)
        require_current_schema(engine)
    finally:
        engine.dispose()


def test_migration_adopts_legacy_database_without_rewriting_rows(db_url):
    engine = make_engine(db_url)
    try:
        Base.metadata.create_all(engine)
        with session_factory(engine)() as db:
            db.add(Job(id="legacy-job", tenant="synthetic", source="erp_a",
                       idempotency_key="stored-token", fingerprint="stored-hash",
                       status="completed", received=1, resources_written=2))
            db.commit()
        upgrade_database(engine)
        upgrade_database(engine)
        require_current_schema(engine)
        with session_factory(engine)() as db:
            assert db.get(Job, "legacy-job").resources_written == 2
    finally:
        engine.dispose()


def test_migration_rejects_drifted_legacy_schema(db_url):
    engine = make_engine(db_url)
    try:
        with engine.begin() as connection:
            connection.execute(text("CREATE TABLE ingestion_jobs (id VARCHAR(40) PRIMARY KEY)"))
        with pytest.raises(RuntimeError, match="differs"):
            upgrade_database(engine)
    finally:
        engine.dispose()
