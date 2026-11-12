"""add mitigation plan cancellation

Revision ID: d101ffa8f2bd
Revises: 05e96f657914
Create Date: 2026-11-12 23:33:19.899887
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = 'd101ffa8f2bd'
down_revision: str | None = '05e96f657914'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


CANCELLED_BY_FK = "mitigation_plans_cancelled_by_id_fkey"
CANCEL_CHECK = "ck_plan_cancellation_complete"
VALUES_WITHOUT_CANCELLED = ("ASSIGNED", "IN_PROGRESS", "SUBMITTED", "VERIFIED", "REJECTED")


def upgrade() -> None:
    # Nowej wartości ENUM-a nie wolno użyć w tej samej transakcji (CHECK niżej jej używa) – osobny commit.
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE plan_status ADD VALUE IF NOT EXISTS 'CANCELLED'")
    op.add_column('mitigation_plans', sa.Column('cancelled_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('mitigation_plans', sa.Column('cancelled_by_id', sa.Integer(), nullable=True))
    op.add_column('mitigation_plans', sa.Column('cancel_reason', sa.Text(), nullable=True))
    op.create_foreign_key(CANCELLED_BY_FK, 'mitigation_plans', 'users', ['cancelled_by_id'], ['id'], ondelete='RESTRICT')
    # Alembic nie wykrywa CHECK sam – dopisane ręcznie, zgodnie z modelem.
    op.create_check_constraint(
        CANCEL_CHECK, 'mitigation_plans',
        "(status = 'CANCELLED' AND cancelled_at IS NOT NULL AND cancelled_by_id IS NOT NULL "
        "AND cancel_reason IS NOT NULL) OR (status <> 'CANCELLED' AND cancelled_at IS NULL "
        "AND cancelled_by_id IS NULL AND cancel_reason IS NULL)",
    )


def downgrade() -> None:
    op.drop_constraint(CANCEL_CHECK, 'mitigation_plans', type_='check')
    op.drop_constraint(CANCELLED_BY_FK, 'mitigation_plans', type_='foreignkey')
    op.drop_column('mitigation_plans', 'cancel_reason')
    op.drop_column('mitigation_plans', 'cancelled_by_id')
    op.drop_column('mitigation_plans', 'cancelled_at')
    # Postgres nie usuwa wartości z ENUM-a: nowy typ bez CANCELLED. Anulowane wracają jako przypisane
    # (informacja o anulowaniu zostaje w audit logu).
    op.execute("ALTER TABLE mitigation_plans ALTER COLUMN status DROP DEFAULT")
    op.execute("ALTER TYPE plan_status RENAME TO plan_status_old")
    op.execute(f"CREATE TYPE plan_status AS ENUM ({', '.join(repr(v) for v in VALUES_WITHOUT_CANCELLED)})")
    op.execute("ALTER TABLE mitigation_plans ALTER COLUMN status TYPE plan_status "
               "USING (CASE status::text WHEN 'CANCELLED' THEN 'ASSIGNED' ELSE status::text END)::plan_status")
    op.execute("DROP TYPE plan_status_old")
