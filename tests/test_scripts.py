import json
import pytest
from scripts.export_medallion import run as export
from scripts.synthea_to_erp_a import convert_bundle


def test_synthea_subset():
    bundle = {"resourceType": "Bundle", "entry": [
        {"fullUrl": "urn:uuid:p1", "resource": {"resourceType": "Patient", "id": "P1", "gender": "female", "name": [{"text": "SYNTHETIC NAME"}]}},
        {"resource": {"resourceType": "Encounter", "id": "E1", "status": "finished",
                      "class": {"code": "AMB"}, "subject": {"reference": "urn:uuid:p1"},
                      "period": {"start": "2026-11-20T12:00:00Z"}}},
        {"resource": {"resourceType": "Observation", "id": "O1",
                      "encounter": {"reference": "Encounter/E1"},
                      "code": {"coding": [{"system": "http://loinc.org", "code": "8867-4"}]},
                      "effectiveDateTime": "2026-11-20T12:01:00Z",
                      "valueQuantity": {"value": 71, "code": "/min"}}},
    ]}
    converted = convert_bundle(bundle)
    assert len(converted["records"]) == 1
    assert converted["records"][0]["id_paciente"] == "P1"
    assert "SYNTHETIC NAME" not in json.dumps(converted)
    assert len(converted["records"][0]["observacoes"]) == 1


def test_synthea_invalid():
    with pytest.raises(ValueError):
        convert_bundle({"resourceType": "Patient"})


def test_export(tmp_path, client, erp_a):
    from conftest import head
    client.post("/api/v1/ingest/erp_a", json=erp_a, headers=head())
    path = tmp_path / "exports"
    url = client.app.state.engine.url.render_as_string(hide_password=False)
    export(path, url, "tenant-one")
    summary = json.loads((path / "manifest.json").read_text())
    assert summary["resources"] == 9 and summary["encounters"] == 2
    assert len((path / "gold_encounters_daily.csv").read_text().splitlines()) == 3
    assert "SYN-A" not in (path / "silver_fhir.ndjson").read_text()
    assert "id_paciente" not in (path / "bronze_jobs.ndjson").read_text()
