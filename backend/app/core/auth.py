"""Local-only synthetic demo bearer authentication and scope checks."""

from dataclasses import dataclass
from hmac import compare_digest
from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings, get_settings

bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class DemoPrincipal:
    subject: str
    role: str
    facility_id: str | None = None


def get_demo_principal(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> DemoPrincipal:
    """Resolve configured local demo tokens without logging bearer values."""
    if credentials is None:
        raise HTTPException(status_code=401, detail="demo authentication required")
    token = credentials.credentials
    if compare_digest(token, settings.demo_patient_token):
        return DemoPrincipal(subject="patient-demo", role="patient")
    for pair in settings.demo_professional_accounts.split(","):
        parts = pair.strip().split(":", 1)
        if len(parts) == 2 and compare_digest(token, parts[0]):
            account_role = "clinician" if parts[1] == "reviewer" else "professional"
            return DemoPrincipal(subject=f"professional:{parts[1]}", role=account_role,
                                 facility_id=None if account_role == "clinician" else parts[1])
    raise HTTPException(status_code=401, detail="invalid demo credentials")


def require_role(principal: DemoPrincipal, role: str) -> None:
    if principal.role != role:
        raise HTTPException(status_code=403, detail="demo account does not have this role")


def require_facility(principal: DemoPrincipal, facility_external_id: str) -> None:
    if principal.role != "professional" or principal.facility_id != facility_external_id:
        raise HTTPException(status_code=403, detail="facility-specific access denied")
