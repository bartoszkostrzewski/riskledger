from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.audit.models import AuditAction


class FieldChange(BaseModel):
    old: Any = None
    new: Any = None


class AuditLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    occurred_at: datetime
    actor_id: int | None
    actor_email: str
    action: AuditAction
    entity_type: str
    entity_id: int
    changes: dict[str, FieldChange]
