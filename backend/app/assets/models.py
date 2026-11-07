import enum
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, Enum as SAEnum, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.identity.models import User
from app.risks import scoring

if TYPE_CHECKING:
    from app.risks.models import Risk


class AssetType(str, enum.Enum):
    INFORMATION = "information"
    SOFTWARE = "software"
    HARDWARE = "hardware"
    SERVICE = "service"
    PEOPLE = "people"
    FACILITY = "facility"


class Classification(str, enum.Enum):
    PUBLIC = "public"
    INTERNAL = "internal"
    CONFIDENTIAL = "confidential"
    SECRET = "secret"


class Asset(Base):
    __tablename__ = "assets"
    __table_args__ = (
        CheckConstraint("confidentiality BETWEEN 1 AND 3", name="ck_asset_c"),
        CheckConstraint("integrity BETWEEN 1 AND 3", name="ck_asset_i"),
        CheckConstraint("availability BETWEEN 1 AND 3", name="ck_asset_a"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), index=True)
    description: Mapped[str | None] = mapped_column(Text)
    asset_type: Mapped[AssetType] = mapped_column(SAEnum(AssetType, name="asset_type"))
    classification: Mapped[Classification] = mapped_column(
        SAEnum(Classification, name="classification"), default=Classification.INTERNAL
    )
    location: Mapped[str | None] = mapped_column(String(200))

    # Skala CIA: 1 (niska) … 3 (wysoka)
    confidentiality: Mapped[int] = mapped_column(Integer, default=1)
    integrity: Mapped[int] = mapped_column(Integer, default=1)
    availability: Mapped[int] = mapped_column(Integer, default=1)

    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    # Soft delete: aktywo wycofane z ewidencji zostaje w bazie razem z historią ryzyk i audit logiem.
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    owner: Mapped[User | None] = relationship(back_populates="assets")
    risks: Mapped[list["Risk"]] = relationship(back_populates="asset", cascade="all, delete-orphan")

    @property
    def criticality(self) -> int:
        return scoring.asset_criticality(self.confidentiality, self.integrity, self.availability)
