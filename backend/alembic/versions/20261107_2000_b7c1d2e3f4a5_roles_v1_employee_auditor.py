"""roles v1: asset_owner -> employee, new auditor role

Revision ID: b7c1d2e3f4a5
Revises: 21b04fa9d978
Create Date: 2026-11-07 20:00:00

Enumy w bazie są zapisane jako NAZWY (ASSET_OWNER), stąd zmiany na nazwach, nie na wartościach z API.
Istniejące konta ASSET_OWNER po upgrade działają jako EMPLOYEE (RENAME VALUE zachowuje dane w wierszach).
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = 'b7c1d2e3f4a5'
down_revision: str | None = '21b04fa9d978'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TYPE user_role RENAME VALUE 'ASSET_OWNER' TO 'EMPLOYEE'")
    # ADD VALUE jest dozwolone w transakcji (PG 12+), ale nowej wartości nie wolno użyć w tej samej
    # transakcji. Ta migracja jej nie używa, więc wystarczy zwykły tryb transakcyjny Alembica.
    op.execute("ALTER TYPE user_role ADD VALUE IF NOT EXISTS 'AUDITOR'")


def downgrade() -> None:
    # Postgres nie umie usunąć wartości z typu ENUM. Odtwarzamy typ bez AUDITOR, ale tylko wtedy,
    # gdy nikt nie ma tej roli – cicha zamiana ról audytorów na inne byłaby utratą danych.
    bind = op.get_bind()
    auditors = bind.execute(sa.text("SELECT count(*) FROM users WHERE role::text = 'AUDITOR'")).scalar_one()
    if auditors:
        raise RuntimeError(
            f"Nie można cofnąć migracji: {auditors} kont(a) ma rolę AUDITOR. "
            "Zmień im rolę, zanim wykonasz downgrade."
        )
    op.execute("ALTER TYPE user_role RENAME TO user_role_v1")
    op.execute("CREATE TYPE user_role AS ENUM ('ADMIN', 'RISK_MANAGER', 'ASSET_OWNER', 'BOARD')")
    op.execute(
        "ALTER TABLE users ALTER COLUMN role TYPE user_role USING "
        "(CASE role::text WHEN 'EMPLOYEE' THEN 'ASSET_OWNER' ELSE role::text END)::user_role"
    )
    op.execute("DROP TYPE user_role_v1")
