import pytest
from pydantic import ValidationError
from hospitalbridge.config import Principal
from hospitalbridge.schemas import SourceA
from hospitalbridge.security import token, lookup_principal
from hospitalbridge.transform import canonical, resources


def test_token_stability_scoping():
    one = token("pat", "h1", "erp_a", "123", "secret")
    assert one == token("pat", "h1", "erp_a", "123", "secret")
    assert one != token("pat", "h2", "erp_a", "123", "secret")
    assert one != token("pat", "h1", "erp_b", "123", "secret")
    assert "123" not in one


def test_time_zone_utc(erp_a):
    resource = resources("erp_a", "h", canonical("erp_a", erp_a["records"][0]), "secret")
    enc = next(payload for k, payload, _ in resource if k == "Encounter")
    assert enc["period"]["start"] == "2026-11-20T12:15:00Z"
    assert enc["subject"]["reference"].startswith("Patient/pat-")


def test_condition_optional(erp_b):
    result = resources("erp_b", "h", canonical("erp_b", erp_b["records"][1]), "secret")
    assert [r[0] for r in result] == ["Patient", "Encounter"]


def test_strict_no_unknown_fields(erp_a):
    payload = erp_a["records"][0]
    payload["cpf"] = "000.000.000-00"
    with pytest.raises(ValidationError):
        SourceA.model_validate(payload)


def test_date_must_have_timezone(erp_a):
    erp_a["records"][0]["dt_entrada"] = "2026-11-23T10:00:00"
    with pytest.raises(ValueError, match="timezone_required"):
        resources("erp_a", "h", canonical("erp_a", erp_a["records"][0]), "secret")


def test_gender_mapping(erp_a):
    assert canonical("erp_a", erp_a["records"][0]).gender == "female"


def test_unknown_source(erp_a):
    with pytest.raises(ValueError):
        canonical("unknown", erp_a["records"][0])


def test_principal_lookup_rejects_missing():
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as err:
        lookup_principal(None, {"key": Principal("t", "reader")})
    assert err.value.status_code == 401
