import json
import pytest
from hospitalbridge.config import load_auth_keys, get_secret


def test_production_rejects_demo_keys(monkeypatch):
    monkeypatch.setenv('HB_ENV', 'production')
    monkeypatch.delenv('HB_AUTH_KEYS_JSON', raising=False)
    monkeypatch.delenv('HB_PSEUDONYM_SECRET', raising=False)
    with pytest.raises(ValueError, match='HB_AUTH_KEYS_JSON'):
        load_auth_keys()
    with pytest.raises(ValueError, match='HB_PSEUDONYM_SECRET'):
        get_secret()


def test_auth_keys_require_role_and_length(monkeypatch):
    monkeypatch.setenv('HB_AUTH_KEYS_JSON', json.dumps({'short': {'tenant': 't', 'role': 'admin'}}))
    with pytest.raises(ValueError, match='at least 16'):
        load_auth_keys()
    monkeypatch.setenv('HB_AUTH_KEYS_JSON', json.dumps({'long-enough-key-xyz': {'tenant': 't', 'role': 'owner'}}))
    with pytest.raises(ValueError, match='role'):
        load_auth_keys()


def test_valid_config_non_demo(monkeypatch):
    monkeypatch.setenv('HB_ENV', 'production')
    monkeypatch.setenv('HB_PSEUDONYM_SECRET', 'proper-super-long-demo-test-secret-123456')
    monkeypatch.setenv('HB_AUTH_KEYS_JSON', json.dumps({'a-long-secret-test': {'tenant': 'h01', 'role': 'reader'}}))
    assert load_auth_keys()['a-long-secret-test'].tenant == 'h01'
    assert get_secret().startswith('proper')


def test_staging_rejects_explicit_default_secret(monkeypatch):
    from hospitalbridge.config import DEMO_SECRET

    monkeypatch.setenv("HB_ENV", "staging")
    monkeypatch.setenv("HB_PSEUDONYM_SECRET", DEMO_SECRET)
    with pytest.raises(ValueError, match="HB_PSEUDONYM_SECRET"):
        get_secret()
