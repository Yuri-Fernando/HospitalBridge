import copy
import json
import pytest
from conftest import admin, head, other, reader


def test_health_public(client):
    r = client.get("/healthz")
    assert r.status_code == 200 and r.json()["mode"] == "synthetic-poc"


def test_authentication_required(client):
    assert client.get("/fhir/Patient").status_code == 401
    assert client.get("/fhir/Patient", headers={"Authorization": "Bearer bogus"}).status_code == 401


def test_reader_cannot_ingest(client, erp_a):
    assert client.post("/api/v1/ingest/erp_a", json=erp_a,
                       headers={**reader(), "Idempotency-Key": "cant-write-key"}).status_code == 403


def test_ingestor_cannot_read(client):
    assert client.get("/fhir/Patient", headers=head()).status_code == 403


def test_unknown_source(client, erp_a):
    assert client.post("/api/v1/ingest/not-real", json=erp_a, headers=head()).status_code == 404


def test_key_required(client, erp_a):
    r = client.post("/api/v1/ingest/erp_a", json=erp_a, headers={"Authorization": "Bearer test-ingest-long-secret"})
    assert r.status_code == 422


def test_bad_key_format(client, erp_a):
    assert client.post("/api/v1/ingest/erp_a", json=erp_a, headers=head(idem="bad")).status_code == 400


def test_ingest_a_end_to_end(client, erp_a):
    r = client.post("/api/v1/ingest/erp_a", json=erp_a, headers=head())
    assert r.status_code == 200, r.text
    assert r.json()["resources_written"] == 9  # 2 patients, 2 enc, 2 conditions, 3 obs
    patients = client.get("/fhir/Patient", headers=reader()).json()
    assert patients["resourceType"] == "Bundle" and patients["type"] == "searchset"
    assert patients["total"] == 2
    pid = patients["entry"][0]["resource"]["id"]
    assert pid.startswith("pat-") and "SYN" not in json.dumps(patients)
    patient = client.get(f"/fhir/Patient/{pid}", headers=reader()).json()
    assert patient["resourceType"] == "Patient" and "name" not in patient
    obs = client.get("/fhir/Observation", headers=reader()).json()
    assert obs["total"] == 3
    assert all(x["resource"]["code"]["coding"][0]["system"] == "http://loinc.org" for x in obs["entry"])
    assert client.get("/fhir/Observation", params={"patient": f"Patient/{pid}"},
                      headers=reader()).json()["total"] >= 1
    assert client.get("/api/v1/jobs/" + r.json()["job_id"], headers=reader()).json()["status"] == "completed"


def test_idempotency_replay(client, erp_a):
    a = client.post("/api/v1/ingest/erp_a", json=erp_a, headers=head())
    b = client.post("/api/v1/ingest/erp_a", json=erp_a, headers=head())
    assert a.json() == b.json()
    assert client.get("/fhir/Encounter", headers=reader()).json()["total"] == 2
    assert client.get("/api/v1/analytics/summary", headers=reader()).json()["jobs"] == {"completed": 1}


def test_idempotency_conflict(client, erp_a):
    assert client.post("/api/v1/ingest/erp_a", json=erp_a, headers=head()).status_code == 200
    changed = copy.deepcopy(erp_a)
    changed["records"][0]["id_paciente"] = "SYN-NOT-SAME"
    assert client.post("/api/v1/ingest/erp_a", json=changed, headers=head()).status_code == 409


def test_upsert_new_key_no_duplicate_resources(client, erp_a):
    assert client.post("/api/v1/ingest/erp_a", json=erp_a, headers=head()).status_code == 200
    erp_a["records"][0]["observacoes"][0]["valor"] = 85
    assert client.post("/api/v1/ingest/erp_a", json=erp_a,
                       headers=head(idem="second-different-key")).status_code == 200
    assert client.get("/fhir/Observation", headers=reader()).json()["total"] == 3
    assert any(e["resource"]["valueQuantity"]["value"] == 85 for e in
               client.get("/fhir/Observation", headers=reader()).json()["entry"])


def test_b_source(client, erp_b):
    r = client.post("/api/v1/ingest/erp_b", json=erp_b, headers=head())
    assert r.status_code == 200 and r.json()["resources_written"] == 6
    assert client.get("/fhir/Encounter", headers=reader()).json()["total"] == 2


@pytest.mark.parametrize("mutation", [
    lambda d: d["records"][0].update({"dt_entrada": "2026-11-20T10:00:00"}),
    lambda d: d["records"][0].update({"id_paciente": ""}),
    lambda d: d["records"][0].update({"extra_phi": "FULL NAME - MUST NEVER PERSIST"}),
    lambda d: d["records"][0]["observacoes"][0].update({"codigo_loinc": "XYZ"}),
    lambda d: d["records"][0].update({"tipo_atendimento": "BAD"}),
])
def test_quarantine_atomic_and_safe(client, erp_a, mutation):
    mutation(erp_a)
    res = client.post("/api/v1/ingest/erp_a", json=erp_a, headers=head())
    assert res.status_code == 422
    assert res.json()["detail"]["error_code"] == "schema_or_semantic_validation_failed"
    assert "FULL NAME" not in res.text
    assert client.get("/fhir/Patient", headers=reader()).json()["total"] == 0
    assert len(client.get("/api/v1/quarantine", headers=admin()).json()) == 1
    assert "FULL NAME" not in json.dumps(client.get("/api/v1/quarantine", headers=admin()).json())
    assert client.post("/api/v1/ingest/erp_a", json=erp_a, headers=head()).status_code == 422


def test_invalid_batch_cardinality(client):
    assert client.post("/api/v1/ingest/erp_a", json={"records": []}, headers=head()).status_code == 422
    assert client.post("/api/v1/ingest/erp_a", json={"records": [{}] * 101}, headers=head()).status_code == 422


def test_tenant_isolation(client, erp_a):
    result = client.post("/api/v1/ingest/erp_a", json=erp_a, headers=head()).json()
    assert client.get("/api/v1/jobs/" + result["job_id"], headers=other()).status_code == 404
    assert client.get("/fhir/Patient", headers=other()).json()["total"] == 0
    assert client.get("/api/v1/analytics/summary", headers=other()).json()["resources"] == {}


def test_admin_can_read_ingest_and_audit(client, erp_a):
    r = client.post("/api/v1/ingest/erp_a", json=erp_a, headers=admin() | {"Idempotency-Key": "admin-ingest-key-1"})
    assert r.status_code == 200
    assert client.get("/fhir/Encounter", headers=admin()).status_code == 200
    audits = client.get("/api/v1/audit", headers=admin()).json()
    assert any(a["action"] == "ingest" for a in audits)
    assert client.get("/api/v1/audit", headers=reader()).status_code == 403


def test_pagination(client, erp_a):
    client.post("/api/v1/ingest/erp_a", json=erp_a, headers=head())
    assert len(client.get("/fhir/Patient", params={"_count": 1}, headers=reader()).json()["entry"]) == 1
    assert len(client.get("/fhir/Patient", params={"_offset": 1, "_count": 1},
                          headers=reader()).json()["entry"]) == 1
    assert client.get("/fhir/Patient", params={"_count": 0}, headers=reader()).status_code == 422


def test_fhir_not_found_and_unsupported(client):
    assert client.get("/fhir/Patient/nonexisting", headers=reader()).status_code == 404
    assert client.get("/fhir/AllergyIntolerance", headers=reader()).status_code == 404
    assert client.get("/fhir/metadata", headers=reader()).json()["fhirVersion"] == "4.0.1"


def test_summary_mapping_and_dashboard(client, erp_a):
    client.post("/api/v1/ingest/erp_a", json=erp_a, headers=head())
    counts = client.get("/api/v1/analytics/summary", headers=reader()).json()
    assert counts["resources"]["Observation"] == 3
    assert counts["completed_jobs_by_source"] == {"erp_a": 1}
    assert client.get("/api/v1/catalog/mappings", headers=reader()).json()["mappings"]
    page = client.get("/demo")
    assert page.status_code == 200 and "HospitalBridge" in page.text


def test_validation_response_never_echoes_sensitive_input(client):
    r = client.post('/api/v1/ingest/erp_a', json={'records': 'SENSITIVE PATIENT NAME'}, headers=head())
    assert r.status_code == 422
    assert 'SENSITIVE PATIENT NAME' not in r.text
    assert r.json()['error_code'] == 'request_validation_failed'


def test_different_tenants_same_source_ids_are_separate(client, erp_a):
    first = client.post('/api/v1/ingest/erp_a', json=erp_a, headers=head())
    second = client.post('/api/v1/ingest/erp_a', json=erp_a,
                         headers={**other(), 'Idempotency-Key': 'two-tenants-same-key'})
    assert first.status_code == 200 and second.status_code == 200
    first_ids = {x['resource']['id'] for x in client.get('/fhir/Patient', headers=reader()).json()['entry']}
    second_ids = {x['resource']['id'] for x in client.get('/fhir/Patient', headers=other()).json()['entry']}
    assert len(first_ids) == 2 and len(second_ids) == 2
    assert not first_ids.intersection(second_ids)


def test_conflicting_encounter_subject_rolls_back(client, erp_a):
    original = client.post('/api/v1/ingest/erp_a', json=erp_a, headers=head())
    assert original.status_code == 200
    erp_a['records'][0]['id_paciente'] = 'SYN-OTHER-PATIENT'
    conflict = client.post('/api/v1/ingest/erp_a', json=erp_a,
                           headers=head(idem='encounter-conflict-key'))
    assert conflict.status_code == 409
    assert client.get('/fhir/Patient', headers=reader()).json()['total'] == 2


def test_database_excludes_raw_external_ids(client, erp_a):
    from hospitalbridge.database import Resource, Job
    from sqlalchemy.orm import Session
    client.post('/api/v1/ingest/erp_a', json=erp_a, headers=head())
    with Session(client.app.state.engine) as db:
        resources = db.query(Resource).all()
        jobs = db.query(Job).all()
        serialized = json.dumps([r.payload for r in resources])
        assert 'SYN-A-' not in serialized
        assert all(j.idempotency_key != 'unit-batch-key-001' for j in jobs)


def test_validation_response_omits_unknown_field_names(client, erp_a):
    erp_a["SYNTHETIC PRIVATE LABEL"] = "synthetic value"
    response = client.post("/api/v1/ingest/erp_a", json=erp_a, headers=head())
    assert response.status_code == 422
    assert response.json()["fields"] == ["body"]
    assert "SYNTHETIC PRIVATE LABEL" not in response.text


def test_malformed_json_is_sanitized(client):
    response = client.post("/api/v1/ingest/erp_a", content=b'{"synthetic marker":',
                           headers={**head(), "Content-Type": "application/json"})
    assert response.status_code == 422
    assert "synthetic marker" not in response.text


def test_ingest_byte_limit(client):
    def chunks():
        yield b'{"records":[{"large":"'
        yield b"x" * (512 * 1024)
        yield b"y" * (512 * 1024)
        yield b'"}]}'

    response = client.post("/api/v1/ingest/erp_a", content=chunks(),
                           headers={**head(), "Content-Type": "application/json"})
    assert response.status_code == 413
    assert client.get("/api/v1/analytics/summary", headers=reader()).json()["jobs"] == {}


def test_conflicting_observation_encounter_rolls_back(client, erp_a):
    original = copy.deepcopy(erp_a["records"][0])
    original["id_atendimento"] = "SYN:ENC"
    original["observacoes"] = [original["observacoes"][0]]
    original["observacoes"][0]["id"] = "OBS"
    accepted = client.post("/api/v1/ingest/erp_a", json={"records": [original]}, headers=head())
    assert accepted.status_code == 200

    changed = copy.deepcopy(original)
    changed["id_atendimento"] = "SYN"
    changed["observacoes"][0]["id"] = "ENC:OBS"
    conflict = client.post("/api/v1/ingest/erp_a", json={"records": [changed]},
                           headers=head(idem="ambiguous-observation-id"))
    assert conflict.status_code == 409
    assert client.get("/fhir/Encounter", headers=reader()).json()["total"] == 1
    assert client.get("/fhir/Observation", headers=reader()).json()["total"] == 1
