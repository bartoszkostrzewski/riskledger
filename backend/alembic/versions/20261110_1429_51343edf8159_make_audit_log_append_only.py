"""make audit log append only

Baza sama odrzuca UPDATE, DELETE i TRUNCATE na audit_log – niezależnie od tego, kto je wysyła
(błąd w kodzie, SQL injection, ręczna zmiana przez psql). Superuser może trigger wyłączyć,
ale taka zmiana jest wykrywalna przez łańcuch hashy wpisów.

Revision ID: 51343edf8159
Revises: 92ea73cd09ce
Create Date: 2026-11-10 14:29:42.150593
"""
from collections.abc import Sequence

from alembic import op


revision: str = '51343edf8159'
down_revision: str | None = '92ea73cd09ce'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FK = "audit_log_actor_id_fkey"


def upgrade() -> None:
    # SET NULL przy usunięciu konta byłby UPDATE-em wpisu, który trigger i tak odrzuci – stąd RESTRICT.
    op.drop_constraint(FK, 'audit_log', type_='foreignkey')
    op.create_foreign_key(FK, 'audit_log', 'users', ['actor_id'], ['id'], ondelete='RESTRICT')

    op.execute("""
        CREATE FUNCTION audit_log_reject_change() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'audit_log jest tylko do dopisywania: % jest zabronione', TG_OP
                USING ERRCODE = 'insufficient_privilege';
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER audit_log_append_only
        BEFORE UPDATE OR DELETE ON audit_log
        FOR EACH ROW EXECUTE FUNCTION audit_log_reject_change()
    """)
    # Trigger wierszowy nie łapie TRUNCATE (czyści tabelę bez przeglądania wierszy) – potrzebny osobny.
    op.execute("""
        CREATE TRIGGER audit_log_no_truncate
        BEFORE TRUNCATE ON audit_log
        FOR EACH STATEMENT EXECUTE FUNCTION audit_log_reject_change()
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER audit_log_no_truncate ON audit_log")
    op.execute("DROP TRIGGER audit_log_append_only ON audit_log")
    op.execute("DROP FUNCTION audit_log_reject_change()")
    op.drop_constraint(FK, 'audit_log', type_='foreignkey')
    op.create_foreign_key(FK, 'audit_log', 'users', ['actor_id'], ['id'], ondelete='SET NULL')
