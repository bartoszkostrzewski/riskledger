"""Testy na prawdziwym PostgreSQL (w kontenerze): `docker compose exec backend pytest -m postgres`.

Każdy test dostaje świeżą, osobną bazę `grc_test_<losowe>` na tym samym serwerze co baza deweloperska.
Dane deweloperskie nie są dotykane; baza testowa jest usuwana po teście.
"""
import uuid
from collections.abc import Callable, Generator
from contextlib import contextmanager
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, make_url

from app.core.config import settings

BACKEND = Path(__file__).resolve().parents[2]


def _admin_engine() -> Engine:
    # CREATE/DROP DATABASE nie działa w transakcji, stąd AUTOCOMMIT.
    return create_engine(make_url(settings.database_url).set(database="postgres"), isolation_level="AUTOCOMMIT")


@contextmanager
def temporary_database() -> Generator[str, None, None]:
    """Nowa, pusta baza na czas bloku `with`; zwraca jej adres."""
    if not settings.database_url.startswith("postgresql"):
        pytest.skip("wymaga PostgreSQL")
    name = f"grc_test_{uuid.uuid4().hex[:8]}"
    admin = _admin_engine()
    with admin.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    url = make_url(settings.database_url).set(database=name).render_as_string(hide_password=False)
    try:
        yield url
    finally:
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()


@pytest.fixture
def pg_url() -> Generator[str, None, None]:
    with temporary_database() as url:
        yield url


@pytest.fixture
def alembic_cfg(pg_url) -> Config:
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    cfg.attributes["database_url"] = pg_url
    return cfg


@pytest.fixture
def migrate(alembic_cfg) -> Callable[[str], None]:
    """migrate("head") / migrate("-1") / migrate("base") na bazie testowej."""
    def _run(target: str) -> None:
        if target == "base" or target.startswith("-"):
            command.downgrade(alembic_cfg, target)
        else:
            command.upgrade(alembic_cfg, target)
    return _run


@pytest.fixture
def pg_engine(pg_url) -> Generator[Engine, None, None]:
    eng = create_engine(pg_url)
    yield eng
    eng.dispose()
