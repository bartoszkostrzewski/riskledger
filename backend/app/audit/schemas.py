from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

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
    # Pozwala audytorowi zweryfikować łańcuch także własnym narzędziem, poza aplikacją.
    prev_hash: str
    hash: str
    hash_version: int


class AuditVerifyRead(BaseModel):
    """Wynik przeliczenia łańcucha hashy od pierwszego wpisu."""
    valid: bool
    entries_checked: int
    last_entry_id: int | None
    chain_hash: str = Field(description="Hash ostatniego poprawnego wpisu – zapisz go jako checkpoint poza systemem")
    first_broken_id: int | None = None
    reason: str | None = None
    checkpoint_matches: bool | None = Field(default=None, description="None, gdy nie podano checkpointu")
    algorithm: str
    hash_version: int
    verified_at: datetime
