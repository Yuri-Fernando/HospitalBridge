import json
import os
import uuid
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from hospitalbridge.app import create_app
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.schema import CreateSchema, DropSchema

from hospitalbridge.config import Principal
from hospitalbridge.migrate import upgrade_database

ROOT = Path(__file__).resolve().parents[1]
KEYS = {"test-admin-long-secret": Principal("tenant-one", "admin"),
        "test-ingest-long-secret": Principal("tenant-one", "ingest"),
        "test-reader-long-secret": Principal("tenant-one", "reader"),
        "test-other-long-secret": Principal("tenant-two", "admin")}


@pytest.fixture
def db_url(tmp_path):
    test_db = os.getenv("HB_TEST_DATABASE_URL")
    if not test_db:
        yield f"sqlite:///{tmp_path / 'test.db'}"
        return

    schema = f"hb_test_{uuid.uuid4().hex}"
    admin_engine = create_engine(test_db, hide_parameters=True)
    try:
        with admin_engine.begin() as connection:
            connection.execute(CreateSchema(schema))
        try:
            url = make_url(test_db)
            options = " ".join(filter(None, [url.query.get("options"), f"-csearch_path={schema}"]))
            yield url.update_query_dict({"options": options}).render_as_string(hide_password=False)
        finally:
            with admin_engine.begin() as connection:
                connection.execute(DropSchema(schema, cascade=True))
    finally:
        admin_engine.dispose()


@pytest.fixture
def app(db_url):
    instance = create_app(db_url=db_url, secret="test-only-32-char-secret-for-hmac", auth_keys=KEYS)
    upgrade_database(instance.state.engine)
    yield instance
    instance.state.engine.dispose()


@pytest.fixture
def client(app):
    with TestClient(app) as c:
        yield c


@pytest.fixture
def erp_a():
    return json.loads((ROOT / "examples/erp_a.json").read_text())


@pytest.fixture
def erp_b():
    return json.loads((ROOT / "examples/erp_b.json").read_text())


def head(role="ingest", idem="unit-batch-key-001"):
    return {"Authorization": f"Bearer test-{role}-long-secret", "Idempotency-Key": idem}


def reader():
    return {"Authorization": "Bearer test-reader-long-secret"}


def admin():
    return {"Authorization": "Bearer test-admin-long-secret"}


def other():
    return {"Authorization": "Bearer test-other-long-secret"}
