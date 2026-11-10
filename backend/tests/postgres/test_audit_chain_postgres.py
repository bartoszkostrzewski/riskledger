"""Łańcuch hashy na prawdziwym PostgreSQL: równoległe zapisy i uzupełnienie istniejących wpisów przez migrację."""
import threading

import pytest
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from app import models  # noqa: F401
from app.audit import service as audit
from app.audit.models import AuditAction
from app.identity.models import Role, User

pytestmark = pytest.mark.postgres

PARALLEL = 6


def test_parallel_writes_keep_one_linear_chain(migrate, pg_engine):
    migrate("head")
    Session = sessionmaker(bind=pg_engine, expire_on_commit=False)
    with Session() as s:
        users = [User(email=f"u{i}@x.pl", full_name=f"U {i}", role=Role.EMPLOYEE, hashed_password="x")
                 for i in range(PARALLEL)]
        s.add_all(users)
        s.commit()
        ids = [u.id for u in users]

    barrier = threading.Barrier(PARALLEL)
    errors: list[Exception] = []

    def write(user_id: int) -> None:
        try:
            with Session() as s:
                user = s.get(User, user_id)
                before = audit.snapshot(user)
                user.full_name = f"Zmienione {user_id}"
                barrier.wait()
                audit.record(s, actor=None, action=AuditAction.UPDATE, entity=user, before=before)
                s.commit()
        except Exception as exc:   # błąd w wątku nie przerwałby testu sam
            errors.append(exc)

    threads = [threading.Thread(target=write, args=(i,)) for i in ids]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert errors == []
    with Session() as s:
        result = audit.verify_chain(s)
    assert result.valid and result.entries_checked == PARALLEL


def test_migration_hashes_existing_entries(migrate, pg_engine):
    # Wpisy sprzed łańcucha (akcje zapisane jako NAZWY enuma, jak robi to SQLAlchemy).
    migrate("51343edf8159")
    with pg_engine.begin() as conn:
        for action in ("CREATE", "UPDATE", "ARCHIVE"):
            conn.execute(text(
                "INSERT INTO audit_log (actor_email, action, entity_type, entity_id, changes) "
                "VALUES ('system', :a, 'assets', 1, '{\"name\": {\"old\": \"A\", \"new\": \"B\"}}')"
            ), {"a": action})
    migrate("head")

    Session = sessionmaker(bind=pg_engine)
    with Session() as s:
        result = audit.verify_chain(s)
        assert result.valid and result.entries_checked == 3
        # Trigger po migracji znów działa.
        with pytest.raises(Exception, match="tylko do dopisywania"):
            s.execute(text("UPDATE audit_log SET entity_id = 2"))


def test_duplicate_predecessor_is_rejected(migrate, pg_engine):
    migrate("head")
    with pg_engine.connect() as conn:
        insert = text(
            "INSERT INTO audit_log (actor_email, action, entity_type, entity_id, changes, prev_hash, hash, hash_version) "
            "VALUES ('system', 'CREATE', 'assets', 1, '{}', :p, :h, 1)"
        )
        conn.execute(insert, {"p": "0" * 64, "h": "a" * 64})
        with pytest.raises(Exception, match="prev_hash"):
            conn.execute(insert, {"p": "0" * 64, "h": "b" * 64})
