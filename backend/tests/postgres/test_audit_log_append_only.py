"""Audit log tylko do dopisywania: baza odrzuca UPDATE, DELETE i TRUNCATE (trigger z migracji 51343edf8159)."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

pytestmark = pytest.mark.postgres

REVISION = "51343edf8159"
INSERT = text(
    "INSERT INTO audit_log (actor_email, action, entity_type, entity_id, changes) "
    "VALUES ('system', 'create', 'users', 1, '{}') RETURNING id"
)


def _insert(conn) -> int:
    return conn.execute(INSERT).scalar_one()


@pytest.mark.parametrize("statement", [
    "UPDATE audit_log SET actor_email = 'ktos-inny' WHERE id = :id",
    "DELETE FROM audit_log WHERE id = :id",
    "TRUNCATE audit_log",
])
def test_changes_are_rejected(migrate, pg_engine, statement):
    migrate(REVISION)
    with pg_engine.begin() as conn:
        entry_id = _insert(conn)
    with pg_engine.connect() as conn:
        with pytest.raises(DBAPIError, match="tylko do dopisywania"):
            conn.execute(text(statement), {"id": entry_id})
    with pg_engine.connect() as conn:
        assert conn.execute(text("SELECT actor_email FROM audit_log WHERE id = :id"), {"id": entry_id}).scalar() == "system"


def test_inserts_still_work(migrate, pg_engine):
    migrate(REVISION)
    with pg_engine.begin() as conn:
        _insert(conn)
        _insert(conn)
        assert conn.execute(text("SELECT count(*) FROM audit_log")).scalar() == 2


def test_account_with_log_entries_cannot_be_deleted(migrate, pg_engine):
    migrate(REVISION)
    with pg_engine.begin() as conn:
        user_id = conn.execute(text(
            "INSERT INTO users (email, full_name, hashed_password, role, is_active) "
            "VALUES ('a@x.pl', 'Admin', 'x', 'ADMIN', true) RETURNING id"
        )).scalar_one()
        conn.execute(text(
            "INSERT INTO audit_log (actor_id, actor_email, action, entity_type, entity_id, changes) "
            "VALUES (:u, 'a@x.pl', 'create', 'users', :u, '{}')"
        ), {"u": user_id})
    with pg_engine.connect() as conn:
        with pytest.raises(DBAPIError, match="audit_log_actor_id_fkey"):
            conn.execute(text("DELETE FROM users WHERE id = :u"), {"u": user_id})


def test_downgrade_removes_protection_and_upgrade_restores_it(migrate, pg_engine):
    migrate(REVISION)
    migrate("-1")
    with pg_engine.begin() as conn:
        entry_id = _insert(conn)
        conn.execute(text("UPDATE audit_log SET actor_email = 'zmienione' WHERE id = :id"), {"id": entry_id})
    migrate(REVISION)
    with pg_engine.connect() as conn:
        with pytest.raises(DBAPIError):
            conn.execute(text("DELETE FROM audit_log WHERE id = :id"), {"id": entry_id})
