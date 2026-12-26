"""Kopia zapasowa: pg_dump -Fc (jak scripts/backup-db.ps1) i pg_restore do nowej, pustej bazy.

Narzędzia muszą być w tej samej wersji głównej co serwer: nowszy pg_restore wysyła ustawienia, których starszy
serwer nie zna. Bez nich test jest pomijany, a w CI (zmienna CI) kończy się błędem, żeby nie zniknął po cichu.
"""
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import sessionmaker

from app.audit import service as audit
from app.audit.models import AuditAction
from app.core.database import Base, get_db
from app.identity.models import Role, User
from app.main import app
from tests.conftest import TEST_PASSWORD, headers_for
from tests.postgres.conftest import temporary_database

pytestmark = pytest.mark.postgres


def _find_tool(name: str, major: int) -> str | None:
    # Najpierw katalog pakietu postgresql-client-<wersja> (Debian, Ubuntu), potem PATH.
    candidates = [f"/usr/lib/postgresql/{major}/bin/{name}", shutil.which(name)]
    for path in candidates:
        if path and Path(path).exists():
            version = subprocess.run([path, "--version"], capture_output=True, text=True, check=True).stdout   # noqa: S603
            if (found := re.search(r"\) (\d+)", version)) and int(found.group(1)) == major:
                return path
    return None


@pytest.fixture
def pg_tools(pg_engine) -> tuple[str, str]:
    with pg_engine.connect() as conn:
        major = int(conn.execute(text("SHOW server_version_num")).scalar_one()) // 10_000
    tools = _find_tool("pg_dump", major), _find_tool("pg_restore", major)
    if None in tools:
        message = f"brak pg_dump/pg_restore w wersji {major} (pakiet postgresql-client-{major})"
        if os.environ.get("CI"):
            pytest.fail(f"{message} – w CI ten test musi się wykonać")
        pytest.skip(message)
    return tools


@pytest.fixture
def restored_engine():
    """Druga, pusta baza – bez migracji: cały schemat ma pochodzić z kopii."""
    with temporary_database() as url:
        engine = create_engine(url)
        yield engine
        engine.dispose()


def _run(tool: str, engine: Engine, *args: str) -> None:
    url = make_url(engine.url)
    command = [tool, "-h", url.host, "-p", str(url.port or 5432), "-U", url.username, "-d", url.database, *args]
    # Hasło w zmiennej środowiskowej, a nie w poleceniu (byłoby widoczne na liście procesów).
    result = subprocess.run(command, env={**os.environ, "PGPASSWORD": url.password or ""},   # noqa: S603
                            capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stderr


def _create_data(session) -> None:
    """Konto, aktywo i ryzyko z oceną przez API – każdy krok zostawia wpis w dzienniku audytu."""
    admin, rm = (User(email=f"{role.value}@x.pl", full_name=role.value, role=role, hashed_password="x")
                 for role in (Role.ADMIN, Role.RISK_MANAGER))
    session.add_all([admin, rm])
    session.commit()
    app.dependency_overrides[get_db] = lambda: session
    try:
        client = TestClient(app)

        def post(path: str, user: User, **payload) -> dict:
            r = client.post(f"/api/v1/{path}", json=payload, headers=headers_for(user))
            assert r.status_code == 201, r.text
            return r.json()

        post("users", admin, email="jan@x.pl", full_name="Jan Zażółć", role="employee", password=TEST_PASSWORD)
        asset = post("assets", rm, name="Baza klientów", asset_type="information",
                     confidentiality=3, integrity=2, availability=1)
        threat = post("threats", rm, name="Szyfrowanie danych (test kopii)", source="human_deliberate")
        post("risks", rm, asset_id=asset["id"], threat_id=threat["id"], assessment={"likelihood": 4, "impact": 5})
    finally:
        app.dependency_overrides.pop(get_db)


def _row_counts(engine: Engine) -> dict[str, int]:
    with engine.connect() as conn:
        return {t.name: conn.execute(select(func.count()).select_from(t)).scalar_one() for t in Base.metadata.sorted_tables}


def test_kopia_odtwarza_dane_lancuch_i_ochrone_dziennika(migrate, pg_engine, pg_tools, restored_engine, tmp_path):
    pg_dump, pg_restore = pg_tools
    migrate("head")
    with sessionmaker(bind=pg_engine, expire_on_commit=False)() as s:
        _create_data(s)
        original_chain = audit.verify_chain(s)
    assert original_chain.valid and original_chain.entries_checked >= 4

    dump = tmp_path / "kopia.dump"
    _run(pg_dump, pg_engine, "-Fc", "-f", str(dump))
    _run(pg_restore, restored_engine, "--exit-on-error", str(dump))

    # Liczba wierszy: wszystkie tabele jak w oryginale, a główne na pewno niepuste.
    counts = _row_counts(restored_engine)
    assert counts == _row_counts(pg_engine)
    assert all(counts[name] > 0 for name in ("users", "assets", "threats", "risks", "risk_assessments", "audit_log")), counts

    with sessionmaker(bind=restored_engine, expire_on_commit=False)() as s:
        # Łańcuch: ta sama funkcja i ten sam klucz HMAC co w aplikacji, ten sam ostatni skrót.
        assert audit.verify_chain(s) == original_chain

    # Wyzwalacze: istniejących wpisów nadal nie da się zmienić ani usunąć.
    for statement in ("UPDATE audit_log SET actor_email = 'ktos-inny'", "DELETE FROM audit_log", "TRUNCATE audit_log"):
        with restored_engine.connect() as conn, pytest.raises(DBAPIError, match="tylko do dopisywania"):
            conn.execute(text(statement))

    # Praca po odtworzeniu: nowy wpis dołącza się do tego samego łańcucha (sekwencje i skróty zachowane).
    with sessionmaker(bind=restored_engine, expire_on_commit=False)() as s:
        user = s.scalar(select(User).where(User.email == "jan@x.pl"))
        before = audit.snapshot(user)
        user.full_name = "Jan Nowy"
        audit.record(s, actor=None, action=AuditAction.UPDATE, entity=user, before=before)
        s.commit()
        after = audit.verify_chain(s)
    assert after.valid and after.entries_checked == original_chain.entries_checked + 1
