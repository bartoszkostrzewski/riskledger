"""Akceptacja ryzyka na prawdziwym PostgreSQL: równoległe decyzje i wnioski, ograniczenia."""
import threading
import time
from datetime import date, timedelta

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.assets.models import Asset, AssetType
from app.core.errors import Conflict
from app.identity.models import Role, User
from app.risks import acceptances
from app.risks.models import AcceptanceStatus, Risk, RiskAcceptance, RiskStatus, TreatmentStrategy
from app.risks.schemas import AcceptanceApprove, AcceptanceReject, AcceptanceRequest
from app.threats.models import Threat, ThreatSource

pytestmark = pytest.mark.postgres

REQUEST = AcceptanceRequest(justification="Koszt zabezpieczeń przewyższa stratę",
                            valid_until=date.today() + timedelta(days=90))


@pytest.fixture
def world(migrate, pg_engine):
    """Ryzyko 20 (ponad apetytem 9) ze strategią akceptacji, właściciel i dwóch członków zarządu."""
    migrate("head")
    Session = sessionmaker(bind=pg_engine, expire_on_commit=False)
    with Session() as s:
        owner, b1, b2 = (User(email=f"{n}@x.pl", full_name=n, role=role, hashed_password="x")
                         for n, role in (("owner", Role.EMPLOYEE), ("b1", Role.BOARD), ("b2", Role.BOARD)))
        s.add_all([owner, b1, b2])
        s.flush()
        asset = Asset(name="ERP", asset_type=AssetType.SOFTWARE, confidentiality=3, integrity=3, availability=3)
        threat = Threat(name="Awaria", source=ThreatSource.TECHNICAL)
        s.add_all([asset, threat])
        s.flush()
        risk = Risk(asset_id=asset.id, threat_id=threat.id, likelihood=4, impact=5, status=RiskStatus.ASSESSED,
                    treatment=TreatmentStrategy.ACCEPT, risk_owner_id=owner.id)
        s.add(risk)
        s.commit()
        return Session, (owner.id, b1.id, b2.id), risk.id


def _run_concurrently(*jobs):
    barrier = threading.Barrier(len(jobs))
    results: list[str] = []

    def wrap(job):
        barrier.wait()
        try:
            job()
            results.append("ok")
        except Conflict:
            results.append("conflict")

    threads = [threading.Thread(target=wrap, args=(job,)) for job in jobs]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return sorted(results)


def test_concurrent_approve_and_reject(world, monkeypatch):
    Session, (owner_id, b1, b2), risk_id = world
    # Opóźnienie po założeniu blokad, a przed sprawdzeniem statusu: bez blokady wiersza obie decyzje
    # przeszłyby sprawdzenie „oczekuje” i zapisały się jedna po drugiej.
    original = acceptances._other_board_members

    def slow(db, user):
        time.sleep(0.3)
        return original(db, user)

    monkeypatch.setattr(acceptances, "_other_board_members", slow)
    with Session() as s:
        acceptance_id = acceptances.request(s, s.get(User, owner_id), risk_id, REQUEST).id

    def decide(user_id, approve):
        with Session() as s:
            user = s.get(User, user_id)
            if approve:
                acceptances.approve(s, user, acceptance_id, AcceptanceApprove())
            else:
                acceptances.reject(s, user, acceptance_id, AcceptanceReject(note="Wymagamy redukcji"))

    assert _run_concurrently(lambda: decide(b1, True), lambda: decide(b2, False)) == ["conflict", "ok"]
    with Session() as s:
        status = s.get(RiskAcceptance, acceptance_id).status
        risk_status = s.get(Risk, risk_id).status
    assert (status, risk_status) in {(AcceptanceStatus.VALID, RiskStatus.ACCEPTED),
                                     (AcceptanceStatus.REJECTED, RiskStatus.ASSESSED)}


def test_concurrent_requests(world):
    """Dwa równoległe wnioski tego samego właściciela: przechodzi jeden (blokada ryzyka i UNIQUE na aktywnych)."""
    Session, (owner_id, _, _), risk_id = world

    def request():
        with Session() as s:
            acceptances.request(s, s.get(User, owner_id), risk_id, REQUEST)

    assert _run_concurrently(request, request) == ["conflict", "ok"]


def test_one_active_acceptance_per_risk(world):
    Session, (owner_id, _, _), risk_id = world
    with Session() as s:
        for _ in range(2):
            s.add(RiskAcceptance(risk_id=risk_id, accepted_score=20, settings_id=1, appetite=9, within_appetite=False,
                                 justification="x" * 10, valid_until=date.today() + timedelta(days=30),
                                 requested_by_id=owner_id, status=AcceptanceStatus.PENDING))
        with pytest.raises(IntegrityError):
            s.commit()


@pytest.mark.parametrize("values", [
    {"status": AcceptanceStatus.VALID},                                    # ważna bez decyzji
    {"status": AcceptanceStatus.REJECTED, "decided_at": date.today()},     # odrzucona bez uzasadnienia i decydującego
    {"status": AcceptanceStatus.REVOKED},                                  # cofnięta bez kto, kiedy, dlaczego
    {"status": AcceptanceStatus.PENDING, "accepted_score": 30},
])
def test_check_constraints(world, values):
    Session, (owner_id, _, _), risk_id = world
    with Session() as s:
        s.add(RiskAcceptance(**{
            "risk_id": risk_id, "accepted_score": 20, "settings_id": 1, "appetite": 9, "within_appetite": False,
            "justification": "x" * 10, "valid_until": date.today(), "requested_by_id": owner_id, **values,
        }))
        with pytest.raises(IntegrityError):
            s.commit()
