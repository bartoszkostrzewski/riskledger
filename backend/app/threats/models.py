import enum
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum as SAEnum, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.risks.models import Risk


class ThreatSource(str, enum.Enum):
    HUMAN_DELIBERATE = "human_deliberate"
    HUMAN_ACCIDENTAL = "human_accidental"
    TECHNICAL = "technical"
    ENVIRONMENTAL = "environmental"


class Threat(Base):
    """Katalog zagrożeń (np. z ISO 27005 Annex / BSI IT-Grundschutz)."""
    __tablename__ = "threats"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str | None] = mapped_column(String(30), unique=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    source: Mapped[ThreatSource] = mapped_column(SAEnum(ThreatSource, name="threat_source"))
    # Soft delete: ryzyka trzymają FK z RESTRICT, a historia ocen musi zostać czytelna.
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    risks: Mapped[list["Risk"]] = relationship(back_populates="threat")
