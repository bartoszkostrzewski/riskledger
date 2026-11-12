"""add risk closure

Revision ID: 05e96f657914
Revises: 70518cba17cf
Create Date: 2026-11-12 23:11:01.520844
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = '05e96f657914'
down_revision: str | None = '70518cba17cf'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


CLOSED_BY_FK = "risks_closed_by_id_fkey"
CLOSURE_CHECK = "ck_risk_closure_complete"


def upgrade() -> None:
    op.add_column('risks', sa.Column('closed_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('risks', sa.Column('closed_by_id', sa.Integer(), nullable=True))
    op.add_column('risks', sa.Column('close_reason', sa.Enum('NO_LONGER_EXISTS', 'REDUCED', name='close_reason', native_enum=False, length=30), nullable=True))
    op.add_column('risks', sa.Column('close_justification', sa.Text(), nullable=True))
    op.add_column('risks', sa.Column('close_evidence', sa.Text(), nullable=True))
    op.create_foreign_key(CLOSED_BY_FK, 'risks', 'users', ['closed_by_id'], ['id'], ondelete='RESTRICT')
    # Dotąd nie dało się zamknąć ryzyka przez aplikację. Gdyby w bazie było ryzyko „closed” bez zapisu
    # zamknięcia, CHECK by się nie utworzył – migracja zatrzyma się wtedy z czytelnym błędem Postgresa.
    # Alembic nie wykrywa CHECK sam – dopisane ręcznie, zgodnie z modelem.
    op.create_check_constraint(
        CLOSURE_CHECK, 'risks',
        "(status = 'CLOSED' AND closed_at IS NOT NULL AND closed_by_id IS NOT NULL AND close_reason IS NOT NULL "
        "AND close_justification IS NOT NULL) OR (status <> 'CLOSED' AND closed_at IS NULL AND closed_by_id IS NULL "
        "AND close_reason IS NULL AND close_justification IS NULL AND close_evidence IS NULL)",
    )


def downgrade() -> None:
    op.drop_constraint(CLOSURE_CHECK, 'risks', type_='check')
    op.drop_constraint(CLOSED_BY_FK, 'risks', type_='foreignkey')
    op.drop_column('risks', 'close_evidence')
    op.drop_column('risks', 'close_justification')
    op.drop_column('risks', 'close_reason')
    op.drop_column('risks', 'closed_by_id')
    op.drop_column('risks', 'closed_at')
