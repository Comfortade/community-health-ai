"""Case event API schema."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models.enums import CaseEventType, CaseStatus


class CaseEventRead(BaseModel):
    """Auditable case event response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    case_id: UUID
    event_type: CaseEventType
    previous_status: CaseStatus | None
    new_status: CaseStatus | None
    actor: str
    created_at: datetime
