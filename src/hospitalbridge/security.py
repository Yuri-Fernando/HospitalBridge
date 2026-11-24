import hashlib
import hmac
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from .config import Principal, get_secret

bearer = HTTPBearer(auto_error=False)


def lookup_principal(credentials: HTTPAuthorizationCredentials | None, key_map: dict) -> Principal:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    submitted = credentials.credentials.encode("utf-8")
    for key, principal in key_map.items():
        if hmac.compare_digest(key.encode("utf-8"), submitted):
            return principal
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")


def require(role: str):
    def guard(principal: Principal = Depends(get_principal)) -> Principal:
        if principal.role not in {role, "admin"}:
            raise HTTPException(status_code=403, detail="Forbidden")
        return principal
    return guard


def get_principal():
    """Overridden at app factory level; no ambient shared global credentials."""
    raise RuntimeError("get_principal dependency was not configured")


def token(kind: str, tenant: str, source: str, external_id: str, secret: str | None = None) -> str:
    digest = hmac.new((secret or get_secret()).encode(),
                      f"{tenant}|{kind}|{source}|{external_id}".encode(), hashlib.sha256).hexdigest()
    return f"{kind}-{digest[:28]}"
