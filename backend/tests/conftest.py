"""Testy na SQLite w pamięci: szybkie i odizolowane od bazy deweloperskiej.

Uwaga: create_all jest tu dozwolone, bo to baza testowa. Aplikacja tworzy schemat wyłącznie przez Alembic.
"""
from collections.abc import Callable, Generator
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app import models  # noqa: F401  (rejestruje modele w Base.metadata)
from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app
from app.models import RiskSettings, Role, SettingsStatus, User
from app.identity import security
from app.risks import scoring


@pytest.fixture(autouse=True)
def local_auth_mode(monkeypatch):
    """Testy logują się lokalnym tokenem niezależnie od AUTH_MODE kontenera (w compose: oidc).
    Tryb oidc sprawdzają osobne testy z własnym kluczem RSA (tests/api/test_oidc.py)."""
    monkeypatch.setattr(settings, "auth_mode", "local")


@pytest.fixture
def engine():
    # StaticPool: wszystkie połączenia współdzielą tę samą bazę w pamięci.
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)

    @event.listens_for(eng, "connect")
    def _enable_fk(dbapi_conn, _):
        # SQLite domyślnie ignoruje klucze obce.
        dbapi_conn.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(eng)
    # Jak migracja: wersja 1 apetytu i progów z wartościami początkowymi.
    with Session(eng) as s:
        s.add(RiskSettings(
            version=1, appetite=scoring.DEFAULT_APPETITE, low_max=scoring.DEFAULT_THRESHOLDS.low_max,
            medium_max=scoring.DEFAULT_THRESHOLDS.medium_max, high_max=scoring.DEFAULT_THRESHOLDS.high_max,
            justification="Wartości początkowe", status=SettingsStatus.APPROVED, decided_at=datetime.now(timezone.utc),
        ))
        s.commit()
    yield eng
    eng.dispose()


@pytest.fixture
def db(engine) -> Generator[Session, None, None]:
    session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)()
    yield session
    session.close()


@pytest.fixture
def client(db) -> Generator[TestClient, None, None]:
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


# ───────────────────────────── Użytkownicy i tokeny ─────────────────────────────
TEST_PASSWORD = "correct-horse-battery-staple"


@pytest.fixture(scope="session")
def test_password_hash() -> str:
    # Argon2 jest celowo wolny – liczymy hash raz na całą sesję testów.
    return security.hash_password(TEST_PASSWORD)


@pytest.fixture
def make_user(db, test_password_hash) -> Callable[..., User]:
    counter = iter(range(1, 10_000))

    def _make(role: Role = Role.ADMIN, *, email: str | None = None, is_active: bool = True) -> User:
        n = next(counter)
        user = User(
            email=email or f"{role.value}{n}@example.com",
            full_name=f"Test {role.value} {n}",
            role=role,
            is_active=is_active,
            hashed_password=test_password_hash,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user

    return _make


def token_for(user: User, *, expires_minutes: int | None = None) -> str:
    return security.create_access_token(
        str(user.id),
        role=user.role.value,
        secret=settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
        expires_minutes=expires_minutes or settings.access_token_expire_minutes,
    )


def headers_for(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {token_for(user)}"}


@pytest.fixture
def auth_headers(make_user) -> Callable[[Role], dict[str, str]]:
    """auth_headers(Role.BOARD) → nagłówki nowego użytkownika o tej roli."""
    return lambda role=Role.ADMIN: headers_for(make_user(role))


class NoNetworkOsv:
    """OSV.dev bez sieci: każdy pakiet bez podatności. Testy z podatnościami podmieniają to własnym klientem."""

    def query(self, packages):
        return [[] for _ in packages]

    def details(self, osv_id):
        raise AssertionError(f"test pytał OSV.dev o {osv_id} bez podmienionego klienta")

    def close(self):
        pass


@pytest.fixture(autouse=True)
def no_network_osv(monkeypatch):
    from app.assets import vulnerabilities
    monkeypatch.setattr(vulnerabilities, "make_client", NoNetworkOsv)


class NoNetworkTsa:
    """Testy nie łączą się z prawdziwym urzędem znacznika czasu – test sam podaje klienta (FakeTsa)."""
    def __init__(self, *_a, **_kw):
        raise AssertionError("Test próbował połączyć się z prawdziwym TSA – podaj client_factory z FakeTsa")


@pytest.fixture(autouse=True)
def no_network_tsa(monkeypatch):
    from app.audit import checkpoints
    monkeypatch.setattr(checkpoints, "make_client", NoNetworkTsa)


@pytest.fixture(autouse=True)
def isolated_checkpoint_dir(tmp_path, monkeypatch):
    """Katalog punktów kontrolnych tylko dla testu – nie prawdziwy wolumen kontenera (tam mogą leżeć pliki z pracy)."""
    from app.core.config import settings
    monkeypatch.setattr(settings, "audit_checkpoint_dir", str(tmp_path / "audit-checkpoints"))
