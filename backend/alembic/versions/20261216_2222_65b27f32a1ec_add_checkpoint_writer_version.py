"""add checkpoint writer version

Wersja, w której po punkcie kontrolnym powstają nowe wpisy – dolna granica wersji przy weryfikacji. Kolumna
jest pusta dla istniejących punktów: ich treść (podpisana przez TSA) zostaje bez zmian. ADD/DROP COLUMN to DDL,
więc trigger blokujący UPDATE/DELETE wierszy go nie dotyczy.

Revision ID: 65b27f32a1ec
Revises: 5118389761cc
Create Date: 2026-12-16 22:22:33.931349
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = '65b27f32a1ec'
down_revision: str | None = '5118389761cc'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('audit_checkpoints', sa.Column('writer_version', sa.SmallInteger(), nullable=True))


def downgrade() -> None:
    op.drop_column('audit_checkpoints', 'writer_version')
