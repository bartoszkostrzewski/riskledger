"""Testy na SQLite w pamięci: szybkie i odizolowane od bazy deweloperskiej.

Uwaga: create_all jest tu dozwolone, bo to baza testowa. Aplikacja tworzy schemat wyłącznie przez Alembic.
"""
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app import models  # noqa: F401  (rejestruje modele w Base.metadata)
from app.database import Base, get_db
from app.main import app


@pytest.fixture
def engine():
    # StaticPool: wszystkie połączenia współdzielą tę samą bazę w pamięci.
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)

    @event.listens_for(eng, "connect")
    def _enable_fk(dbapi_conn, _):
        # SQLite domyślnie ignoruje klucze obce.
        dbapi_conn.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(eng)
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
