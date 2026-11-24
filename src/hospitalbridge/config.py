"""Configurações da POC. NÃO usar chaves padrão ou SQLite em produção."""
import json
import os
from dataclasses import dataclass


DEMO_SECRET = "DEMO-ONLY-CHANGE-THIS-SECRET-NEVER-USE-IN-PRODUCTION"
DEMO_KEYS = {
    "demo-admin-key": "admin",
    "demo-ingest-key": "ingest",
    "demo-reader-key": "reader",
}


@dataclass(frozen=True)
class Principal:
    tenant: str
    role: str


def load_auth_keys() -> dict[str, Principal]:
    env = os.getenv("HB_ENV", "demo")
    raw = os.getenv("HB_AUTH_KEYS_JSON")
    if raw:
        payload = json.loads(raw)
        if not isinstance(payload, dict) or not payload:
            raise ValueError("HB_AUTH_KEYS_JSON must be a non-empty JSON object")
        values = {}
        for key, obj in payload.items():
            if env != "demo" and key in DEMO_KEYS:
                raise ValueError("Demo API keys are disallowed outside demo")
            if not isinstance(key, str) or len(key) < 16:
                raise ValueError("API keys must be at least 16 characters")
            if not isinstance(obj, dict) or obj.get("role") not in {"admin", "ingest", "reader"}:
                raise ValueError("Invalid role")
            tenant = obj.get("tenant")
            if not isinstance(tenant, str) or not 1 <= len(tenant) <= 80:
                raise ValueError("Tenant must contain 1 to 80 characters")
            values[key] = Principal(tenant=tenant, role=obj["role"])
        return values
    if env != "demo":
        raise ValueError("HB_AUTH_KEYS_JSON required when HB_ENV is not demo")
    return {key: Principal("demo", role) for key, role in DEMO_KEYS.items()}


def get_secret() -> str:
    env = os.getenv("HB_ENV", "demo")
    key = os.getenv("HB_PSEUDONYM_SECRET")
    if env != "demo" and (not key or len(key) < 32 or key == DEMO_SECRET):
        raise ValueError("HB_PSEUDONYM_SECRET >=32 characters required outside demo")
    return key or DEMO_SECRET


def database_url() -> str:
    return os.getenv("HB_DATABASE_URL", "sqlite:///./hospitalbridge.db")
