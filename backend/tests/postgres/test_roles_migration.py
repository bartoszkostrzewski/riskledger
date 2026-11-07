import pytest
from alembic import command
from sqlalchemy import text

pytestmark = pytest.mark.postgres

ROLES_V1 = "b7c1d2e3f4a5"
BEFORE = "21b04fa9d978"


def _add_user(conn, email: str, role: str) -> None:
    conn.execute(
        text("INSERT INTO users (email, full_name, hashed_password, role, is_active) "
             "VALUES (:e, 'Test', 'x', CAST(:r AS user_role), true)"),
        {"e": email, "r": role},
    )


def test_asset_owner_becomes_employee_and_back(alembic_cfg, pg_engine):
    command.upgrade(alembic_cfg, BEFORE)
    with pg_engine.begin() as conn:
        _add_user(conn, "owner@example.com", "ASSET_OWNER")

    command.upgrade(alembic_cfg, ROLES_V1)
    with pg_engine.connect() as conn:
        assert conn.scalar(text("SELECT role::text FROM users")) == "EMPLOYEE"
        values = conn.scalars(text("SELECT unnest(enum_range(NULL::user_role))::text")).all()
    assert values == ["ADMIN", "RISK_MANAGER", "EMPLOYEE", "BOARD", "AUDITOR"]

    command.downgrade(alembic_cfg, BEFORE)
    with pg_engine.connect() as conn:
        assert conn.scalar(text("SELECT role::text FROM users")) == "ASSET_OWNER"
        values = conn.scalars(text("SELECT unnest(enum_range(NULL::user_role))::text")).all()
    assert values == ["ADMIN", "RISK_MANAGER", "ASSET_OWNER", "BOARD"]


def test_downgrade_refuses_to_drop_auditors(alembic_cfg, pg_engine):
    command.upgrade(alembic_cfg, ROLES_V1)
    with pg_engine.begin() as conn:
        _add_user(conn, "auditor@example.com", "AUDITOR")
    with pytest.raises(RuntimeError, match="AUDITOR"):
        command.downgrade(alembic_cfg, BEFORE)
    with pg_engine.connect() as conn:
        # Nieudany downgrade niczego nie zmienił: transakcja migracji została wycofana.
        assert conn.scalar(text("SELECT role::text FROM users")) == "AUDITOR"


def test_app_reads_migrated_roles(migrate, pg_engine):
    from sqlalchemy.orm import Session

    from app.identity.models import Role, User

    migrate("head")
    with pg_engine.begin() as conn:
        _add_user(conn, "aud@example.com", "AUDITOR")
        _add_user(conn, "emp@example.com", "EMPLOYEE")
    with Session(pg_engine) as s:
        roles = {u.email: u.role for u in s.query(User)}
    assert roles == {"aud@example.com": Role.AUDITOR, "emp@example.com": Role.EMPLOYEE}
