"""Łańcuch hashy audit logu: zapis przez aplikację, weryfikacja przez audytora i checkpoint z CLI."""
import json

import pytest
from sqlalchemy import select, update

from app.audit.chain import GENESIS_HASH, entry_hash
from app.audit.models import AuditAction, AuditLog
from app.audit.service import content_of
from app.core.config import settings
from app.cli import __main__ as cli
from app.models import Role
from tests.conftest import headers_for

VERIFY = "/api/v1/audit-log/verify"
ASSET = {"name": "Serwer plików", "asset_type": "hardware", "confidentiality": 2, "integrity": 3, "availability": 1}


@pytest.fixture
def auditor(make_user):
    return headers_for(make_user(Role.AUDITOR))


@pytest.fixture
def three_entries(client, make_user):
    rm = headers_for(make_user(Role.RISK_MANAGER))
    for name in ("Serwer A", "Serwer B", "Serwer C"):
        assert client.post("/api/v1/assets", json={**ASSET, "name": name}, headers=rm).status_code == 201


def test_entries_are_linked(db, three_entries):
    entries = db.scalars(select(AuditLog).order_by(AuditLog.id)).all()
    assert entries[0].prev_hash == GENESIS_HASH
    assert all(later.prev_hash == earlier.hash for earlier, later in zip(entries, entries[1:], strict=False))
    assert all(e.hash_version == 2 and len(e.hash) == 64 for e in entries)
    # Nowe wpisy: HMAC kluczem z konfiguracji, a nie zwykły SHA-256 (tego nikt bez klucza nie przeliczy).
    first = entries[0]
    assert first.hash == entry_hash(content_of(first), first.prev_hash, 2, settings.audit_key)
    assert first.hash != entry_hash(content_of(first), first.prev_hash, 1)


def test_old_v1_entries_stay_and_new_entries_continue_with_v2(client, db, make_user, auditor):
    """Dziennik sprzed wersji 2: stare wpisy zostają w wersji 1 (nie przeliczamy historii), nowe są w wersji 2."""
    from datetime import datetime, timezone
    old = AuditLog(occurred_at=datetime(2026, 11, 1, tzinfo=timezone.utc), actor_id=None, actor_email="system",
                   action=AuditAction.CREATE, entity_type="assets", entity_id=1, changes={"name": {"old": None, "new": "X"}},
                   prev_hash=GENESIS_HASH, hash_version=1)
    old.hash = entry_hash(content_of(old), GENESIS_HASH, 1)
    db.add(old)
    db.commit()
    client.post("/api/v1/assets", json={**ASSET, "name": "Serwer nowy"}, headers=headers_for(make_user(Role.RISK_MANAGER)))
    versions = [e.hash_version for e in db.scalars(select(AuditLog).order_by(AuditLog.id)).all()]
    assert versions[0] == 1 and set(versions[1:]) == {2}
    assert client.get(VERIFY, headers=auditor).json()["valid"] is True


def test_untouched_log_verifies(client, auditor, three_entries):
    body = client.get(VERIFY, headers=auditor).json()
    assert body["valid"] is True and body["entries_checked"] == 3
    assert body["algorithm"] == "hmac-sha256" and body["hash_version"] == 2


def test_verification_is_recorded(client, db, make_user, three_entries):
    auditor = make_user(Role.AUDITOR)
    last = db.scalars(select(AuditLog).order_by(AuditLog.id.desc())).first()
    params = {"checkpoint_entry_id": last.id, "checkpoint_hash": last.hash}
    client.get(VERIFY, params=params, headers=headers_for(auditor))

    entry = db.scalars(select(AuditLog).order_by(AuditLog.id.desc())).first()
    assert entry.action == AuditAction.INTEGRITY_VERIFIED and entry.actor_id == auditor.id
    assert entry.entity_type == "audit_log" and entry.entity_id == last.id
    assert entry.changes["valid"]["new"] is True and entry.changes["entries_checked"]["new"] == 3
    assert entry.changes["chain_hash"]["new"] == last.hash and entry.changes["checkpoint_matches"]["new"] is True
    # Wpis o weryfikacji jest częścią łańcucha, a stary checkpoint nadal się zgadza.
    body = client.get(VERIFY, params=params, headers=headers_for(auditor)).json()
    assert body["valid"] is True and body["entries_checked"] == 4 and body["checkpoint_matches"] is True


def test_failed_verification_is_recorded(client, db, auditor, three_entries):
    first = db.scalars(select(AuditLog).order_by(AuditLog.id)).first()
    db.execute(update(AuditLog).where(AuditLog.id == first.id).values(entity_id=999))
    db.commit()
    client.get(VERIFY, headers=auditor)
    entry = db.scalars(select(AuditLog).order_by(AuditLog.id.desc())).first()
    assert entry.action == AuditAction.INTEGRITY_VERIFIED
    assert entry.changes["valid"]["new"] is False and entry.changes["first_broken_id"]["new"] == first.id


def test_verifying_empty_log(client, db, auditor):
    assert client.get(VERIFY, headers=auditor).json()["entries_checked"] == 0
    entry = db.scalars(select(AuditLog)).one()
    assert entry.action == AuditAction.INTEGRITY_VERIFIED and entry.entity_id == 0


def test_tampering_is_detected(client, db, auditor, three_entries):
    # W SQLite nie ma triggera, więc możemy „podrobić” wpis tak, jak zrobiłby to ktoś z dostępem do bazy.
    second = db.scalars(select(AuditLog).order_by(AuditLog.id)).all()[1]
    db.execute(update(AuditLog).where(AuditLog.id == second.id).values(actor_email="ktos-inny@x.pl"))
    db.commit()

    body = client.get(VERIFY, headers=auditor).json()
    assert body["valid"] is False and body["first_broken_id"] == second.id


def test_multiple_entries_in_one_transaction_stay_linked(client, db, make_user, auditor):
    # Zatwierdzenie wniosku zapisuje dwa wpisy w jednej transakcji (wniosek + zmiana roli).
    admin, board, user = make_user(Role.ADMIN), make_user(Role.BOARD), make_user(Role.EMPLOYEE)
    r = client.post("/api/v1/role-requests", json={"user_id": user.id, "role": "risk_manager",
                                                    "justification": "Nowy Risk Manager"}, headers=headers_for(admin))
    client.post(f"/api/v1/role-requests/{r.json()['id']}/approve", json={}, headers=headers_for(board))
    assert client.get(VERIFY, headers=auditor).json()["valid"] is True


def test_checkpoint_detects_removed_last_entries(client, db, auditor, three_entries):
    entries = db.scalars(select(AuditLog).order_by(AuditLog.id)).all()
    params = {"checkpoint_entry_id": entries[-1].id, "checkpoint_hash": entries[-1].hash}
    assert client.get(VERIFY, params=params, headers=auditor).json()["checkpoint_matches"] is True

    # Fałszerz usuwa całą końcówkę (z wpisem o weryfikacji), więc reszta łańcucha sama w sobie jest spójna.
    for entry in db.scalars(select(AuditLog).where(AuditLog.id >= entries[-1].id)).all():
        db.delete(entry)
    db.commit()
    body = client.get(VERIFY, params=params, headers=auditor).json()
    assert body["valid"] is False and body["checkpoint_matches"] is False


@pytest.mark.parametrize("params", [
    {"checkpoint_entry_id": 1},                      # brak hasha
    {"checkpoint_hash": "a" * 64},                   # brak id
    {"checkpoint_entry_id": 1, "checkpoint_hash": "nie-hash"},
])
def test_incomplete_checkpoint_is_rejected(client, auditor, params):
    assert client.get(VERIFY, params=params, headers=auditor).status_code == 422


def test_log_entries_expose_hashes(client, auditor, three_entries):
    entry = client.get("/api/v1/audit-log", headers=auditor).json()[0]
    assert {"prev_hash", "hash", "hash_version"} <= set(entry)


def test_cli_checkpoint(db, monkeypatch, capsys, three_entries):
    monkeypatch.setattr(cli, "SessionLocal", lambda: db)
    assert cli.main(["audit-checkpoint"]) == 0
    checkpoint = json.loads(capsys.readouterr().out)
    last = db.scalars(select(AuditLog).order_by(AuditLog.id.desc())).first()
    assert checkpoint["chain_valid"] is True and checkpoint["entries"] == 3
    assert checkpoint["last_entry_id"] == last.id and checkpoint["chain_hash"] == last.hash
    assert checkpoint["algorithm"] == "hmac-sha256" and checkpoint["hash_version"] == 2


def test_cli_checkpoint_fails_on_broken_chain(db, monkeypatch, capsys, three_entries):
    first = db.scalars(select(AuditLog).order_by(AuditLog.id)).first()
    db.execute(update(AuditLog).where(AuditLog.id == first.id).values(entity_id=999))
    db.commit()
    monkeypatch.setattr(cli, "SessionLocal", lambda: db)
    assert cli.main(["audit-checkpoint"]) == 1
    assert json.loads(capsys.readouterr().out)["first_broken_id"] == first.id
