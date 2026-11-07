import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import text

from app import models  # noqa: F401
from app.core.database import Base

pytestmark = pytest.mark.postgres


def test_full_cycle_upgrade_downgrade_upgrade(migrate, pg_engine):
    migrate("head")
    migrate("base")
    with pg_engine.connect() as conn:
        # Po downgrade do zera nie zostają ani tabele, ani typy ENUM (inaczej kolejny upgrade się wywali).
        tables = conn.scalars(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")).all()
        enums = conn.scalars(text("SELECT typname FROM pg_type WHERE typtype = 'e'")).all()
    assert set(tables) <= {"alembic_version"}
    assert enums == []
    migrate("head")


def test_each_step_down_and_up(alembic_cfg, migrate):
    migrate("head")
    command.downgrade(alembic_cfg, "-1")
    migrate("head")


def test_models_match_migrations(migrate, pg_engine):
    """Odpowiednik `alembic check`: modele i migracje opisują ten sam schemat."""
    migrate("head")
    with pg_engine.connect() as conn:
        ctx = MigrationContext.configure(conn, opts={"compare_type": True})
        assert compare_metadata(ctx, Base.metadata) == []
