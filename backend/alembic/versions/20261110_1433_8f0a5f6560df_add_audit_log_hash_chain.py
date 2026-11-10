"""add audit log hash chain

Dodaje prev_hash / hash / hash_version i wylicza łańcuch dla istniejących wpisów (wersja 1 algorytmu).
Uzupełnienie to UPDATE, który blokuje trigger append-only, więc tylko na czas tej migracji trigger
jest wyłączony – w tej samej transakcji, więc nikt inny nie zdąży nic zmienić.

Revision ID: 8f0a5f6560df
Revises: 51343edf8159
Create Date: 2026-11-10 14:33:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# Tylko funkcje wersji 1 – są zamrożone, więc ta migracja da ten sam wynik także w przyszłości.
from app.audit.chain import GENESIS_HASH, entry_content, entry_hash_v1

revision: str = '8f0a5f6560df'
down_revision: str | None = '51343edf8159'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# W bazie akcja jest zapisana jako NAZWA enuma (CREATE), a hash liczy się z WARTOŚCI (create),
# tak jak w aplikacji. Zamrożona lista akcji z chwili tej migracji.
ACTION_VALUES = {"CREATE": "create", "UPDATE": "update", "ARCHIVE": "archive", "RESTORE": "restore",
                 "APPROVE": "approve", "REJECT": "reject"}


def upgrade() -> None:
    op.add_column('audit_log', sa.Column('prev_hash', sa.String(length=64), nullable=True))
    op.add_column('audit_log', sa.Column('hash', sa.String(length=64), nullable=True))
    op.add_column('audit_log', sa.Column('hash_version', sa.SmallInteger(), nullable=True))

    conn = op.get_bind()
    conn.execute(sa.text("ALTER TABLE audit_log DISABLE TRIGGER audit_log_append_only"))
    rows = conn.execute(sa.text(
        "SELECT id, occurred_at, actor_id, actor_email, action, entity_type, entity_id, changes "
        "FROM audit_log ORDER BY id"
    )).mappings().all()
    prev = GENESIS_HASH
    for row in rows:
        content = entry_content(
            occurred_at=row["occurred_at"], actor_id=row["actor_id"], actor_email=row["actor_email"],
            action=ACTION_VALUES[row["action"]], entity_type=row["entity_type"], entity_id=row["entity_id"],
            changes=row["changes"],
        )
        digest = entry_hash_v1(content, prev)
        conn.execute(sa.text("UPDATE audit_log SET prev_hash = :p, hash = :h, hash_version = 1 WHERE id = :id"),
                     {"p": prev, "h": digest, "id": row["id"]})
        prev = digest
    conn.execute(sa.text("ALTER TABLE audit_log ENABLE TRIGGER audit_log_append_only"))

    op.alter_column('audit_log', 'prev_hash', nullable=False)
    op.alter_column('audit_log', 'hash', nullable=False)
    op.alter_column('audit_log', 'hash_version', nullable=False)
    op.create_unique_constraint('uq_audit_log_prev_hash', 'audit_log', ['prev_hash'])


def downgrade() -> None:
    # DROP COLUMN nie jest UPDATE-em wierszy, więc trigger nie przeszkadza.
    op.drop_constraint('uq_audit_log_prev_hash', 'audit_log', type_='unique')
    op.drop_column('audit_log', 'hash_version')
    op.drop_column('audit_log', 'hash')
    op.drop_column('audit_log', 'prev_hash')
