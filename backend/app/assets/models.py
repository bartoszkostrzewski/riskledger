import enum
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    JSON, CheckConstraint, DateTime, Enum as SAEnum, Float, ForeignKey, Integer, String, Text, UniqueConstraint, func,
)
from sqlalchemy.dialects.postgresql import JSONB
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
    SECRET = "secret"   # noqa: S105 – klasyfikacja „Tajne”, nie hasło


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


class AssetDependency(Base):
    """Aktywo wspierające (np. serwer) wspiera aktywo podstawowe (np. bazę klientów) i dziedziczy jego oceny CIA.

    Cykle blokuje serwis (assets/inheritance.py), samo-zależność i duplikaty – także baza.
    """
    __tablename__ = "asset_dependencies"
    __table_args__ = (
        UniqueConstraint("supporting_asset_id", "primary_asset_id", name="uq_asset_dependency"),
        CheckConstraint("supporting_asset_id <> primary_asset_id", name="ck_asset_dependency_not_self"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    supporting_asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="CASCADE"), index=True)
    primary_asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="CASCADE"), index=True)
    created_by_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    supporting: Mapped[Asset] = relationship(foreign_keys=[supporting_asset_id])
    primary: Mapped[Asset] = relationship(foreign_keys=[primary_asset_id])


# ───────────────────────────── Komponenty i podatności (OSV.dev) ─────────────────────────────
# Ekosystemy pakietów obsługiwane przez OSV.dev (nazwy dokładnie jak w API OSV).
ECOSYSTEMS = ("PyPI", "npm", "Maven", "Go", "NuGet", "crates.io", "RubyGems", "Packagist", "Pub", "Hex",
              "Debian", "Alpine", "Ubuntu")


class AssetComponent(Base):
    """Pakiet w aktywie typu oprogramowanie (np. PyPI django 4.2.1). Na tej podstawie szukamy podatności."""
    __tablename__ = "asset_components"
    __table_args__ = (
        UniqueConstraint("asset_id", "ecosystem", "name", "version", name="uq_asset_components_package"),
        CheckConstraint("ecosystem IN (" + ", ".join(f"'{e}'" for e in ECOSYSTEMS) + ")",
                        name="ck_asset_components_ecosystem"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # CASCADE: komponent jest częścią opisu aktywa (aktywów się zresztą nie usuwa, tylko archiwizuje).
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="CASCADE"), index=True)
    ecosystem: Mapped[str] = mapped_column(String(30))
    name: Mapped[str] = mapped_column(String(200))
    version: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Wynik ostatniego sprawdzenia w OSV.dev; błąd zostaje widoczny, zamiast udawać „brak podatności”.
    last_scanned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    scan_error: Mapped[str | None] = mapped_column(String(500))

    asset: Mapped[Asset] = relationship()
    findings: Mapped[list["ComponentVulnerability"]] = relationship(
        back_populates="component", cascade="all, delete-orphan",
    )


class Vulnerability(Base):
    """Kopia opisu podatności z OSV.dev (cache): nie pytamy o nią przy każdym wyświetleniu."""
    __tablename__ = "vulnerabilities"
    __table_args__ = (
        CheckConstraint("severity_level IS NULL OR severity_level IN ('low', 'medium', 'high', 'critical')",
                        name="ck_vulnerabilities_severity_level"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    osv_id: Mapped[str] = mapped_column(String(100), unique=True)    # np. GHSA-…, PYSEC-…
    aliases: Mapped[list] = mapped_column(JSON().with_variant(JSONB(), "postgresql"), default=list)   # np. CVE-…
    summary: Mapped[str | None] = mapped_column(Text)
    severity_level: Mapped[str | None] = mapped_column(String(10))   # low / medium / high / critical
    cvss_score: Mapped[float | None] = mapped_column(Float)
    cvss_vector: Mapped[str | None] = mapped_column(String(200))
    # Wersje z poprawką osobno dla każdego pakietu: [{"ecosystem", "name", "fixed": [...]}] (assets/osv.py).
    fixed_versions: Mapped[list] = mapped_column(JSON().with_variant(JSONB(), "postgresql"), default=list)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    modified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ComponentVulnerability(Base):
    """Podatność wykryta w komponencie. Przy każdym skanie lista jest odtwarzana: naprawiona wersja ją usuwa."""
    __tablename__ = "component_vulnerabilities"
    __table_args__ = (
        UniqueConstraint("component_id", "vulnerability_id", name="uq_component_vulnerabilities_pair"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    component_id: Mapped[int] = mapped_column(ForeignKey("asset_components.id", ondelete="CASCADE"), index=True)
    vulnerability_id: Mapped[int] = mapped_column(ForeignKey("vulnerabilities.id", ondelete="RESTRICT"), index=True)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    component: Mapped[AssetComponent] = relationship(back_populates="findings")
    vulnerability: Mapped[Vulnerability] = relationship()
