from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from threading import Barrier

from conftest import admin, head, other, reader
from sqlalchemy.exc import OperationalError

import hospitalbridge.app as api


def submit_together(client, requests):
    start = Barrier(len(requests))

    def submit(request):
        body, key = request
        start.wait(timeout=10)
        return client.post("/api/v1/ingest/erp_a", json=body, headers=head(idem=key))

    with ThreadPoolExecutor(max_workers=len(requests)) as workers:
        return list(workers.map(submit, requests))


def test_parallel_valid_replays_create_one_job(client, erp_a):
    responses = submit_together(client, [(erp_a, "parallel-same-key")] * 6)
    assert {r.status_code for r in responses} == {200}
    assert len({r.json()["job_id"] for r in responses}) == 1
    summary = client.get("/api/v1/analytics/summary", headers=reader()).json()
    assert summary["jobs"] == {"completed": 1}
    assert summary["resources"]["Encounter"] == 2
    audits = client.get("/api/v1/audit", headers=admin()).json()
    assert sum(row["action"] == "ingest" for row in audits) == 1


def test_parallel_quarantine_replays_create_one_entry(client, erp_a):
    erp_a["records"][0]["unexpected"] = "synthetic marker"
    responses = submit_together(client, [(erp_a, "parallel-invalid-key")] * 4)
    assert {r.status_code for r in responses} == {422}
    assert len({r.json()["detail"]["job_id"] for r in responses}) == 1
    assert all("synthetic marker" not in r.text for r in responses)
    assert len(client.get("/api/v1/quarantine", headers=admin()).json()) == 1
    assert client.get("/fhir/Patient", headers=reader()).json()["total"] == 0


def test_parallel_changed_payload_same_key_conflicts(client, erp_a):
    changed = deepcopy(erp_a)
    changed["records"][0]["sexo"] = "U"
    responses = submit_together(client, [
        (erp_a, "parallel-changed-key"), (changed, "parallel-changed-key"),
    ])
    assert sorted(r.status_code for r in responses) == [200, 409]


def test_parallel_overlapping_resources_with_distinct_keys(client, erp_a):
    responses = submit_together(client, [
        (erp_a, "parallel-overlap-1"), (erp_a, "parallel-overlap-2"),
    ])
    assert [r.status_code for r in responses] == [200, 200]
    assert responses[0].json()["job_id"] != responses[1].json()["job_id"]
    assert client.get("/fhir/Encounter", headers=reader()).json()["total"] == 2


def test_parallel_competing_encounter_subjects_roll_back_loser(client, erp_a):
    changed = deepcopy(erp_a)
    changed["records"][0]["id_paciente"] = "SYN-OTHER-PATIENT"
    responses = submit_together(client, [
        (erp_a, "parallel-subject-1"), (changed, "parallel-subject-2"),
    ])
    assert sorted(r.status_code for r in responses) == [200, 409]
    summary = client.get("/api/v1/analytics/summary", headers=reader()).json()
    assert summary["jobs"] == {"completed": 1}
    assert summary["resources"]["Patient"] == summary["resources"]["Encounter"] == 2


def test_storage_failure_rolls_back_and_allows_retry(client, erp_a, monkeypatch, caplog):
    upsert = api.upsert_resource
    marker = "synthetic-submitted-record"
    calls = 0

    def fail_second(db, **row):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OperationalError("synthetic insert", [marker], RuntimeError(marker))
        return upsert(db, **row)

    monkeypatch.setattr(api, "upsert_resource", fail_second)
    response = client.post("/api/v1/ingest/erp_a", json=erp_a, headers=head())
    assert response.status_code == 503
    assert marker not in response.text and marker not in caplog.text
    summary = client.get("/api/v1/analytics/summary", headers=reader()).json()
    assert summary["resources"] == summary["jobs"] == {}
    assert not any(row["action"] == "ingest"
                   for row in client.get("/api/v1/audit", headers=admin()).json())
    monkeypatch.setattr(api, "upsert_resource", upsert)
    assert client.post("/api/v1/ingest/erp_a", json=erp_a, headers=head()).status_code == 200


def test_reconciliation_distinguishes_upserts_and_quarantine(client, erp_a):
    for key in ("reconcile-first", "reconcile-repeat"):
        assert client.post("/api/v1/ingest/erp_a", json=erp_a,
                           headers=head(idem=key)).status_code == 200
    assert client.post("/api/v1/ingest/erp_a", json=erp_a,
                       headers=head(idem="reconcile-first")).status_code == 200
    erp_a["records"][0]["sexo"] = "invalid"
    assert client.post("/api/v1/ingest/erp_a", json=erp_a,
                       headers=head(idem="reconcile-invalid")).status_code == 422
    summary = client.get("/api/v1/analytics/summary", headers=reader()).json()
    assert summary["reconciliation_by_source"] == {"erp_a": {
        "accepted_records": 4, "quarantined_records": 2,
        "resource_writes": 18, "distinct_encounters": 2,
    }}
    assert client.get("/api/v1/analytics/summary",
                      headers=other()).json()["reconciliation_by_source"] == {}
