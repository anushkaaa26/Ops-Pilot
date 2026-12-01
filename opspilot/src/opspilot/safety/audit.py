import datetime
import hashlib
import json
from pathlib import Path
from typing import Any, Dict
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt

SECRET_KEY = "dev-only-override-via-env-in-prod"
ALGORITHM = "HS256"
security = HTTPBearer()


class AppendOnlyAuditLogger:
    """Writes tamper-evident, hash-chained JSONL audit records for banking compliance."""

    def __init__(self, log_path: Path = Path("reports/audit_log.jsonl")) -> None:
        self.log_path = log_path
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self._last_hash = "0" * 64

    def log_event(
        self,
        actor: str,
        role: str,
        action: str,
        module: str,
        payload_summary: Dict[str, Any],
        model_version: str = "v1.0",
    ) -> Dict[str, Any]:
        timestamp = datetime.datetime.now(datetime.timezone.utc).isoformat()
        record = {
            "timestamp": timestamp,
            "actor": actor,
            "role": role,
            "action": action,
            "module": module,
            "model_version": model_version,
            "payload_summary": payload_summary,
            "prev_hash": self._last_hash,
        }
        serialized = json.dumps(record, sort_keys=True)
        record_hash = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
        record["record_hash"] = record_hash
        self._last_hash = record_hash

        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")
        return record


def create_jwt_token(sub: str, role: str) -> str:
    return jwt.encode({"sub": sub, "role": role}, SECRET_KEY, algorithm=ALGORITHM)


def require_role(allowed_roles: list[str]):
    def role_checker(credentials: HTTPAuthorizationCredentials = Depends(security)) -> Dict[str, str]:
        try:
            payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
            role = payload.get("role", "viewer")
            if role not in allowed_roles:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Role '{role}' not permitted. Required: {allowed_roles}",
                )
            return {"sub": payload.get("sub", "unknown"), "role": role}
        except jwt.PyJWTError as exc:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token") from exc

    return role_checker
