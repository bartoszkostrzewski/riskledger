"""Ryzyka, historia ich ocen i plany mitygacji."""
import enum
from datetime import date, datetime

from sqlalchemy import (
    JSON, BigInteger, Boolean, CheckConstraint, Date, DateTime, Enum as SAEnum, Float, ForeignKey, Index, Integer, String,
    Text, UniqueConstraint, func, text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.assets.models import Asset
from app.core.database import Base
from app.identity.models import User
from app.risks import scoring
from app.threats.models import Threat


class RiskStatus(str, enum.Enum):
    IDENTIFIED = "identified"
    ASSESSED = "assessed"
    TREATING = "treating"
    ACCEPTED = "accepted"
    CLOSED = "closed"


class CloseReason(str, enum.Enum):
    """Powód zamknięcia ryzyka; wymagania sprawdza risks/workflow.py."""
    NO_LONGER_EXISTS = "no_longer_exists"   # przestało istnieć – decyduje Risk Manager
    REDUCED = "reduced"                     # zredukowane – potwierdza właściciel ryzyka
    ACCEPTED = "accepted"                   # zaakceptowane – ważna akceptacja, potwierdza właściciel ryzyka


class TreatmentStrategy(str, enum.Enum):
    MITIGATE = "mitigate"        # redukcja
    ACCEPT = "accept"            # akceptacja
    TRANSFER = "transfer"        # transfer (np. ubezpieczenie)
    AVOID = "avoid"              # unikanie


class PlanStatus(str, enum.Enum):
    """Cykl zadania: assigned → in_progress → submitted → verified; odrzucenie: submitted → rejected → in_progress.
    Zadanie niezakończone Risk Manager może anulować z uzasadnieniem (cancelled) – zostaje w historii.

    „Po terminie” nie jest statusem: liczy się z daty, żeby nie wymagało zadania w tle.
    """
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    SUBMITTED = "submitted"
    VERIFIED = "verified"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class SubmissionDecision(str, enum.Enum):
    VERIFIED = "verified"
    REJECTED = "rejected"


# Ocena to para (P, S): albo obie wartości, albo żadna. Te same warunki w ryzyku i w historii ocen.
def _pair_checks(prefix: str, likelihood: str, impact: str, *, required: bool) -> tuple[CheckConstraint, ...]:
    scale = f"{likelihood} BETWEEN 1 AND 5 AND {impact} BETWEEN 1 AND 5"
    if required:
        return (CheckConstraint(scale, name=f"ck_{prefix}"),)
    # Jawne IS NOT NULL: dla (3, NULL) samo BETWEEN dałoby NULL, a CHECK przepuszcza NULL jak prawdę.
    return (CheckConstraint(
        f"({likelihood} IS NULL AND {impact} IS NULL) OR "
        f"({likelihood} IS NOT NULL AND {impact} IS NOT NULL AND {scale})",
        name=f"ck_{prefix}",
    ),)


# Szczątkowe po zabezpieczeniach: żadna składowa nie wyższa od nieodłącznej (jak scoring.validate_residual).
RESIDUAL_WITHIN_INHERENT = (
    "residual_likelihood IS NULL OR (residual_likelihood <= likelihood AND residual_impact <= impact)"
)


class Risk(Base):
    """Ryzyko = para (aktywo, zagrożenie) z oceną przed i po zastosowaniu zabezpieczeń.

    Ocena (P, S, wartości szczątkowe) to kopia ostatniego wpisu z `risk_assessments`, zapisywana w tej
    samej transakcji – dzięki temu lista i filtry nie muszą sięgać do historii. Zgłoszenie od właściciela
    aktywa nie ma jeszcze oceny (status `identified`).
    """
    __tablename__ = "risks"
    __table_args__ = (
        UniqueConstraint("asset_id", "threat_id", name="uq_risk_asset_threat"),
        *_pair_checks("risk_inherent", "likelihood", "impact", required=False),
        *_pair_checks("risk_residual", "residual_likelihood", "residual_impact", required=False),
        # Ocena szczątkowa bez nieodłącznej nie ma sensu.
        CheckConstraint("residual_likelihood IS NULL OR likelihood IS NOT NULL", name="ck_risk_residual_after_inherent"),
        CheckConstraint(RESIDUAL_WITHIN_INHERENT, name="ck_risk_residual_within_inherent"),
        # Termin przeglądu wynika z oceny – nieocenione ryzyko go nie ma.
        CheckConstraint("next_review_on IS NULL OR likelihood IS NOT NULL", name="ck_risk_review_after_assessment"),
        # Zamknięte – z kompletnym zapisem zamknięcia (kto, kiedy, dlaczego); otwarte – bez żadnego pola zamknięcia.
        CheckConstraint(
            "(status = 'CLOSED' AND closed_at IS NOT NULL AND closed_by_id IS NOT NULL AND close_reason IS NOT NULL "
            "AND close_justification IS NOT NULL) OR (status <> 'CLOSED' AND closed_at IS NULL AND closed_by_id IS NULL "
            "AND close_reason IS NULL AND close_justification IS NULL AND close_evidence IS NULL)",
            name="ck_risk_closure_complete",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="CASCADE"), index=True)
    threat_id: Mapped[int] = mapped_column(ForeignKey("threats.id", ondelete="RESTRICT"), index=True)
    description: Mapped[str | None] = mapped_column(Text)     # co może się stać (scenariusz)
    vulnerability: Mapped[str | None] = mapped_column(Text)   # podatność wykorzystywana przez zagrożenie

    # Ryzyko nieodłączne (inherent)
    likelihood: Mapped[int | None] = mapped_column(Integer)
    impact: Mapped[int | None] = mapped_column(Integer)
    # Ryzyko szczątkowe (residual) – po wdrożeniu planu
    residual_likelihood: Mapped[int | None] = mapped_column(Integer)
    residual_impact: Mapped[int | None] = mapped_column(Integer)
    # Przegląd okresowy: do tego dnia ryzyko powinno zostać ocenione ponownie (kopia z ostatniej oceny).
    next_review_on: Mapped[date | None] = mapped_column(Date, index=True)

    # Strategię proponuje Risk Manager, a wybiera właściciel ryzyka (rozdział ról).
    proposed_treatment: Mapped[TreatmentStrategy | None] = mapped_column(
        SAEnum(TreatmentStrategy, name="treatment_strategy")
    )
    treatment: Mapped[TreatmentStrategy | None] = mapped_column(SAEnum(TreatmentStrategy, name="treatment_strategy"))
    status: Mapped[RiskStatus] = mapped_column(SAEnum(RiskStatus, name="risk_status"), default=RiskStatus.IDENTIFIED)
    risk_owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    # Kto zgłosił ryzyko. RESTRICT jak w audit logu: konta się tylko dezaktywuje.
    reported_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Zamknięcie: kto, kiedy, z jakiego powodu, uzasadnienie i opcjonalny dowód.
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    close_reason: Mapped[CloseReason | None] = mapped_column(
        SAEnum(CloseReason, name="close_reason", native_enum=False, length=30)
    )
    close_justification: Mapped[str | None] = mapped_column(Text)
    close_evidence: Mapped[str | None] = mapped_column(Text)
    # Zamknięcie przez zastępcę właściciela ryzyka: w czyim imieniu (closed_by = zastępca).
    closed_on_behalf_of_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))

    asset: Mapped[Asset] = relationship(back_populates="risks")
    threat: Mapped[Threat] = relationship(back_populates="risks")
    risk_owner: Mapped[User | None] = relationship(foreign_keys=[risk_owner_id])
    reported_by: Mapped[User | None] = relationship(foreign_keys=[reported_by_id])
    closed_by: Mapped[User | None] = relationship(foreign_keys=[closed_by_id])
    closed_on_behalf_of: Mapped[User | None] = relationship(foreign_keys=[closed_on_behalf_of_id])
    plans: Mapped[list["MitigationPlan"]] = relationship(back_populates="risk")
    assessments: Mapped[list["RiskAssessment"]] = relationship(
        back_populates="risk", order_by="RiskAssessment.id",
    )
    acceptances: Mapped[list["RiskAcceptance"]] = relationship(
        back_populates="risk", order_by="RiskAcceptance.id",
    )

    @property
    def assessed(self) -> bool:
        return self.likelihood is not None

    @property
    def score(self) -> int | None:
        return scoring.risk_score(self.likelihood, self.impact) if self.assessed else None

    @property
    def residual_score(self) -> int | None:
        if self.residual_likelihood is None or self.residual_impact is None:
            return None
        return scoring.risk_score(self.residual_likelihood, self.residual_impact)


class RiskAssessment(Base):
    """Historia ocen: każda ocena Risk Managera to nowy wiersz, nic nie jest nadpisywane."""
    __tablename__ = "risk_assessments"
    __table_args__ = (
        *_pair_checks("risk_assessment_inherent", "likelihood", "impact", required=True),
        *_pair_checks("risk_assessment_residual", "residual_likelihood", "residual_impact", required=False),
        CheckConstraint(RESIDUAL_WITHIN_INHERENT, name="ck_risk_assessment_residual_within_inherent"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # RESTRICT: ryzyk się nie usuwa, a historia ocen musi przetrwać.
    risk_id: Mapped[int] = mapped_column(ForeignKey("risks.id", ondelete="RESTRICT"), index=True)
    likelihood: Mapped[int] = mapped_column(Integer)
    impact: Mapped[int] = mapped_column(Integer)
    residual_likelihood: Mapped[int | None] = mapped_column(Integer)
    residual_impact: Mapped[int | None] = mapped_column(Integer)
    rationale: Mapped[str | None] = mapped_column(Text)
    # Termin następnego przeglądu ustalony przy tej ocenie (null w ocenach sprzed wprowadzenia przeglądów).
    next_review_on: Mapped[date | None] = mapped_column(Date)
    assessed_by_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    assessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    risk: Mapped[Risk] = relationship(back_populates="assessments")
    assessed_by: Mapped[User] = relationship()


class MitigationPlan(Base):
    """Zadanie postępowania z ryzykiem. Tworzy i weryfikuje Risk Manager, realizuje wykonawca (`responsible`)."""
    __tablename__ = "mitigation_plans"
    __table_args__ = (
        # Anulowane – z kompletnym zapisem (kto, kiedy, dlaczego); pozostałe – bez żadnego pola anulowania.
        CheckConstraint(
            "(status = 'CANCELLED' AND cancelled_at IS NOT NULL AND cancelled_by_id IS NOT NULL "
            "AND cancel_reason IS NOT NULL) OR (status <> 'CANCELLED' AND cancelled_at IS NULL "
            "AND cancelled_by_id IS NULL AND cancel_reason IS NULL)",
            name="ck_plan_cancellation_complete",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # RESTRICT: plany są historią postępowania z ryzykiem, nie znikają razem z nim.
    risk_id: Mapped[int] = mapped_column(ForeignKey("risks.id", ondelete="RESTRICT"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    annex_a_control: Mapped[str | None] = mapped_column(String(20))  # np. "A.8.13" (risks/annex_a.py)
    status: Mapped[PlanStatus] = mapped_column(SAEnum(PlanStatus, name="plan_status"), default=PlanStatus.ASSIGNED)
    responsible_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    due_date: Mapped[date | None] = mapped_column(Date)
    completed_at: Mapped[date | None] = mapped_column(Date)   # dzień weryfikacji
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    cancel_reason: Mapped[str | None] = mapped_column(Text)

    risk: Mapped[Risk] = relationship(back_populates="plans")
    responsible: Mapped[User | None] = relationship(foreign_keys=[responsible_id])
    created_by: Mapped[User | None] = relationship(foreign_keys=[created_by_id])
    cancelled_by: Mapped[User | None] = relationship(foreign_keys=[cancelled_by_id])
    submissions: Mapped[list["PlanSubmission"]] = relationship(back_populates="plan", order_by="PlanSubmission.id")


class PlanSubmission(Base):
    """Zgłoszenie wykonania z dowodem i decyzją weryfikującego. Każde zgłoszenie to nowy wiersz:
    odrzucenie niczego nie nadpisuje, a poprawka trafia jako kolejne zgłoszenie."""
    __tablename__ = "plan_submissions"
    __table_args__ = (
        # Decyzja jest kompletna albo jej nie ma; odrzucenie zawsze z uzasadnieniem.
        CheckConstraint(
            "(decision IS NULL AND decided_by_id IS NULL AND decided_at IS NULL) OR "
            "(decision IS NOT NULL AND decided_by_id IS NOT NULL AND decided_at IS NOT NULL)",
            name="ck_plan_submission_decision_complete",
        ),
        CheckConstraint("decision IS DISTINCT FROM 'REJECTED' OR decision_note IS NOT NULL",
                        name="ck_plan_submission_reject_note"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("mitigation_plans.id", ondelete="RESTRICT"), index=True)
    evidence: Mapped[str] = mapped_column(Text)   # opis wykonania, link do dowodu
    submitted_by_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    on_behalf_of_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))   # zastępstwo

    # native_enum=False: zwykły VARCHAR, bez osobnego typu w Postgresie.
    decision: Mapped[SubmissionDecision | None] = mapped_column(
        SAEnum(SubmissionDecision, name="submission_decision", native_enum=False, length=20)
    )
    decided_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decision_note: Mapped[str | None] = mapped_column(Text)
    # Podstawa uprawnienia z silnika (np. "role") i wyjątek od rozdziału obowiązków (no_independent_review).
    decision_basis: Mapped[str | None] = mapped_column(String(30))
    exception: Mapped[str | None] = mapped_column(String(40))

    plan: Mapped[MitigationPlan] = relationship(back_populates="submissions")
    submitted_by: Mapped[User] = relationship(foreign_keys=[submitted_by_id])
    on_behalf_of: Mapped[User | None] = relationship(foreign_keys=[on_behalf_of_id])
    decided_by: Mapped[User | None] = relationship(foreign_keys=[decided_by_id])


class SettingsStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class RiskSettings(Base):
    """Wersja apetytu na ryzyko i progów poziomów. Proponuje Risk Manager, zatwierdza zarząd.

    Obowiązuje zatwierdzona wersja o najwyższym numerze; historia zostaje (wersje się nie zmieniają).
    Wersja 1 z wartościami początkowymi powstaje w migracji.
    """
    __tablename__ = "risk_settings"
    __table_args__ = (
        CheckConstraint("low_max >= 1 AND low_max < medium_max AND medium_max < high_max AND high_max < 25",
                        name="ck_risk_settings_thresholds"),
        CheckConstraint("appetite BETWEEN 1 AND 25", name="ck_risk_settings_appetite"),
        # Numer wersji ma tylko zatwierdzona propozycja.
        CheckConstraint("(status = 'APPROVED') = (version IS NOT NULL)", name="ck_risk_settings_version"),
        CheckConstraint(
            "(status = 'PENDING') = (decided_at IS NULL)", name="ck_risk_settings_decision",
        ),
        CheckConstraint("status <> 'REJECTED' OR decision_note IS NOT NULL", name="ck_risk_settings_reject_note"),
        # Najwyżej jeden oczekujący wniosek: zarząd decyduje o jednej zmianie naraz.
        Index("uq_risk_settings_pending", "status", unique=True,
              postgresql_where=text("status = 'PENDING'"), sqlite_where=text("status = 'PENDING'")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    version: Mapped[int | None] = mapped_column(Integer, unique=True)
    appetite: Mapped[int] = mapped_column(Integer)
    low_max: Mapped[int] = mapped_column(Integer)
    medium_max: Mapped[int] = mapped_column(Integer)
    high_max: Mapped[int] = mapped_column(Integer)
    justification: Mapped[str] = mapped_column(Text)
    # native_enum=False: zwykły VARCHAR, bez osobnego typu w Postgresie.
    status: Mapped[SettingsStatus] = mapped_column(
        SAEnum(SettingsStatus, name="risk_settings_status", native_enum=False, length=20),
    )
    # null tylko dla wersji początkowej z migracji.
    requested_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    decided_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))   # = valid_from po zatwierdzeniu
    decision_note: Mapped[str | None] = mapped_column(Text)

    requested_by: Mapped[User | None] = relationship(foreign_keys=[requested_by_id])
    decided_by: Mapped[User | None] = relationship(foreign_keys=[decided_by_id])

    @property
    def thresholds(self) -> scoring.Thresholds:
        return scoring.Thresholds(self.low_max, self.medium_max, self.high_max)


class AcceptanceStatus(str, enum.Enum):
    """Akceptacja ryzyka. Aktywne (blokują kolejną): PENDING i VALID."""
    PENDING = "pending"                  # ponad apetytem: czeka na decyzję zarządu
    REJECTED = "rejected"                # zarząd odrzucił wniosek
    VALID = "valid"                      # obowiązuje
    REVIEW_REQUIRED = "review_required"  # ocena wzrosła albo nowy apetyt przekroczony – do ponownej decyzji
    EXPIRED = "expired"                  # minął termin ważności
    REVOKED = "revoked"                  # cofnięta przez akceptującego albo zarząd
    SUPERSEDED = "superseded"            # zastąpiona nowszą decyzją


class RiskAcceptance(Base):
    """Decyzja o akceptacji ryzyka z wynikiem i apetytem z chwili decyzji. Historia się nie zmienia –
    zmienia się tylko status (przegląd, wygaśnięcie, cofnięcie, zastąpienie)."""
    __tablename__ = "risk_acceptances"
    __table_args__ = (
        # Najwyżej jedna oczekująca albo ważna akceptacja ryzyka naraz.
        Index("uq_risk_acceptances_active", "risk_id", unique=True,
              postgresql_where=text("status IN ('PENDING', 'VALID')"),
              sqlite_where=text("status IN ('PENDING', 'VALID')")),
        CheckConstraint("accepted_score BETWEEN 1 AND 25", name="ck_risk_acceptance_score"),
        # Oczekująca nie ma decyzji; wynik decyzji ma datę. Cofnięta może jej nie mieć (wycofany wniosek).
        CheckConstraint(
            "(status = 'PENDING' AND decided_at IS NULL) OR status = 'REVOKED' OR "
            "(status NOT IN ('PENDING', 'REVOKED') AND decided_at IS NOT NULL)",
            name="ck_risk_acceptance_decided",
        ),
        CheckConstraint("decided_at IS NULL OR decided_by_id IS NOT NULL", name="ck_risk_acceptance_decider"),
        CheckConstraint("status <> 'REJECTED' OR decision_note IS NOT NULL", name="ck_risk_acceptance_reject_note"),
        CheckConstraint(
            "(status = 'REVOKED') = (revoked_at IS NOT NULL AND revoked_by_id IS NOT NULL AND revoke_reason IS NOT NULL)",
            name="ck_risk_acceptance_revoked",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    risk_id: Mapped[int] = mapped_column(ForeignKey("risks.id", ondelete="RESTRICT"), index=True)
    status: Mapped[AcceptanceStatus] = mapped_column(
        SAEnum(AcceptanceStatus, name="acceptance_status", native_enum=False, length=20)
    )
    # Stan w chwili wniosku: akceptowany wynik (szczątkowy, a bez niego nieodłączny) i obowiązujący apetyt.
    accepted_score: Mapped[int] = mapped_column(Integer)
    settings_id: Mapped[int] = mapped_column(ForeignKey("risk_settings.id", ondelete="RESTRICT"))
    appetite: Mapped[int] = mapped_column(Integer)
    within_appetite: Mapped[bool] = mapped_column(Boolean)
    justification: Mapped[str] = mapped_column(Text)
    controls: Mapped[str | None] = mapped_column(Text)        # istniejące zabezpieczenia
    valid_until: Mapped[date] = mapped_column(Date)

    requested_by_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    decided_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decision_note: Mapped[str | None] = mapped_column(Text)
    decision_basis: Mapped[str | None] = mapped_column(String(30))   # risk_owner / role
    exception: Mapped[str | None] = mapped_column(String(40))        # governance (jednoosobowy zarząd)
    on_behalf_of_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))   # zastępstwo
    review_reason: Mapped[str | None] = mapped_column(Text)          # dlaczego do przeglądu

    revoked_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoke_reason: Mapped[str | None] = mapped_column(Text)

    risk: Mapped[Risk] = relationship(back_populates="acceptances")
    settings: Mapped[RiskSettings] = relationship()
    requested_by: Mapped[User] = relationship(foreign_keys=[requested_by_id])
    decided_by: Mapped[User | None] = relationship(foreign_keys=[decided_by_id])
    revoked_by: Mapped[User | None] = relationship(foreign_keys=[revoked_by_id])
    on_behalf_of: Mapped[User | None] = relationship(foreign_keys=[on_behalf_of_id])


class FairAssessment(Base):
    """Ilościowa analiza ryzyka (FAIR, Monte Carlo): szacunki w PLN, ziarno losowania i wynik.

    Każde przeliczenie to nowy wpis (historia jak przy ocenach jakościowych); obowiązuje najnowszy. Zapisane
    ziarno i liczba iteracji pozwalają odtworzyć dokładnie ten sam wynik (risks/fair.py).
    """
    __tablename__ = "fair_assessments"
    __table_args__ = (
        CheckConstraint("frequency_min >= 0 AND frequency_min <= frequency_most_likely "
                        "AND frequency_most_likely <= frequency_max", name="ck_fair_frequency_order"),
        CheckConstraint("loss_min >= 0 AND loss_min <= loss_most_likely AND loss_most_likely <= loss_max",
                        name="ck_fair_loss_order"),
        CheckConstraint("iterations > 0", name="ck_fair_iterations"),
        CheckConstraint("probability_of_loss BETWEEN 0 AND 1", name="ck_fair_probability"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    risk_id: Mapped[int] = mapped_column(ForeignKey("risks.id", ondelete="RESTRICT"), index=True)
    # Szacunki: zdarzenia straty na rok i strata z jednego zdarzenia w PLN (min / najbardziej prawdopodobna / max).
    frequency_min: Mapped[float] = mapped_column(Float)
    frequency_most_likely: Mapped[float] = mapped_column(Float)
    frequency_max: Mapped[float] = mapped_column(Float)
    loss_min: Mapped[float] = mapped_column(Float)
    loss_most_likely: Mapped[float] = mapped_column(Float)
    loss_max: Mapped[float] = mapped_column(Float)
    rationale: Mapped[str] = mapped_column(Text)   # skąd szacunki (dane historyczne, branżowe, ekspert)
    iterations: Mapped[int] = mapped_column(Integer)
    seed: Mapped[int] = mapped_column(BigInteger)
    # Wynik symulacji (PLN na rok)
    ale: Mapped[float] = mapped_column(Float)
    p10: Mapped[float] = mapped_column(Float)
    p50: Mapped[float] = mapped_column(Float)
    p90: Mapped[float] = mapped_column(Float)
    p95: Mapped[float] = mapped_column(Float)
    probability_of_loss: Mapped[float] = mapped_column(Float)
    lec: Mapped[list] = mapped_column(JSON().with_variant(JSONB(), "postgresql"))   # [[kwota, prawdopodobieństwo], …]
    created_by_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    created_by: Mapped[User] = relationship()
