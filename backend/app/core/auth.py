"""Local professional demo credentials and revocable patient guest sessions."""

from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from hmac import compare_digest
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models import GuestSession

bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class DemoPrincipal:
    subject: str
    role: str
    facility_id: str | None = None


def get_demo_principal(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    settings: Annotated[Settings, Depends(get_settings)],
    database: Annotated[Session, Depends(get_db)],
) -> DemoPrincipal:
    """Resolve professional demo bearer credentials or a patient HttpOnly cookie."""
    if credentials is not None:
        token = credentials.credentials
        if settings.demo_patient_token and compare_digest(token, settings.demo_patient_token):
            return DemoPrincipal(subject="patient-demo", role="patient")
        for pair in settings.demo_professional_accounts.split(","):
            parts = pair.strip().split(":", 1)
            if len(parts) == 2 and compare_digest(token, parts[0]):
                account_role = "clinician" if parts[1] == "reviewer" else "professional"
                return DemoPrincipal(
                    subject=f"professional:{parts[1]}",
                    role=account_role,
                    facility_id=None if account_role == "clinician" else parts[1],
                )
        raise HTTPException(status_code=401, detail="invalid demo credentials")

    cookie_token = request.cookies.get(settings.guest_session_cookie_name)
    if cookie_token:
        digest = sha256(cookie_token.encode()).hexdigest()
        session = database.scalar(select(GuestSession).where(GuestSession.token_digest == digest))
        now = datetime.now(UTC)
        expiry = now
        if session:
            expiry = session.expires_at
            if expiry.tzinfo is None:
                expiry = expiry.replace(tzinfo=UTC)
        if session and session.revoked_at is None and expiry > now:
            return DemoPrincipal(subject=f"guest:{session.patient_id}", role="patient")
    raise HTTPException(status_code=401, detail="patient guest session required")


def require_role(principal: DemoPrincipal, role: str) -> None:
    if principal.role != role:
        raise HTTPException(status_code=403, detail="demo account does not have this role")


def require_facility(principal: DemoPrincipal, facility_external_id: str) -> None:
    if principal.role != "professional" or principal.facility_id != facility_external_id:
        raise HTTPException(status_code=403, detail="facility-specific access denied")
