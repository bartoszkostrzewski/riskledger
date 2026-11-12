"""add mitigation plan lifecycle and submissions

Revision ID: c610d5d3b792
Revises: 5925fda56a75
Create Date: 2026-11-12 22:06:13.633155
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = 'c610d5d3b792'
down_revision: str | None = '5925fda56a75'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


RISK_FK = "mitigation_plans_risk_id_fkey"
CREATED_BY_FK = "mitigation_plans_created_by_id_fkey"

# Nowy cykl zadania. Stare wartości przechodzą na najbliższe nowe; „overdue” nie jest już statusem
# (liczy się z daty), a „done” to zweryfikowane wykonanie.
UPGRADE_MAP = {"PLANNED": "ASSIGNED", "IN_PROGRESS": "IN_PROGRESS", "DONE": "VERIFIED", "OVERDUE": "IN_PROGRESS"}
DOWNGRADE_MAP = {"ASSIGNED": "PLANNED", "IN_PROGRESS": "IN_PROGRESS", "SUBMITTED": "IN_PROGRESS",
                 "REJECTED": "IN_PROGRESS", "VERIFIED": "DONE"}
NEW_VALUES = ("ASSIGNED", "IN_PROGRESS", "SUBMITTED", "VERIFIED", "REJECTED")
OLD_VALUES = ("PLANNED", "IN_PROGRESS", "DONE", "OVERDUE")


def _swap_status_type(values: tuple[str, ...], mapping: dict[str, str], default: str) -> None:
    """Postgres nie usuwa wartości z ENUM-a, więc tworzymy nowy typ i przepisujemy kolumnę przez USING."""
    op.execute("ALTER TABLE mitigation_plans ALTER COLUMN status DROP DEFAULT")
    op.execute("ALTER TYPE plan_status RENAME TO plan_status_old")
    op.execute(f"CREATE TYPE plan_status AS ENUM ({', '.join(repr(v) for v in values)})")
    cases = " ".join(f"WHEN '{old}' THEN '{new}'" for old, new in mapping.items())
    op.execute(f"ALTER TABLE mitigation_plans ALTER COLUMN status TYPE plan_status "
               f"USING (CASE status::text {cases} ELSE '{default}' END)::plan_status")
    op.execute("DROP TYPE plan_status_old")


def upgrade() -> None:
    _swap_status_type(NEW_VALUES, UPGRADE_MAP, "ASSIGNED")

    op.create_table('plan_submissions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('plan_id', sa.Integer(), nullable=False),
    sa.Column('evidence', sa.Text(), nullable=False),
    sa.Column('submitted_by_id', sa.Integer(), nullable=False),
    sa.Column('submitted_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('decision', sa.Enum('VERIFIED', 'REJECTED', name='submission_decision', native_enum=False, length=20), nullable=True),
    sa.Column('decided_by_id', sa.Integer(), nullable=True),
    sa.Column('decided_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('decision_note', sa.Text(), nullable=True),
    sa.Column('decision_basis', sa.String(length=30), nullable=True),
    sa.Column('exception', sa.String(length=40), nullable=True),
    sa.CheckConstraint("decision IS DISTINCT FROM 'REJECTED' OR decision_note IS NOT NULL", name='ck_plan_submission_reject_note'),
    sa.CheckConstraint('(decision IS NULL AND decided_by_id IS NULL AND decided_at IS NULL) OR (decision IS NOT NULL AND decided_by_id IS NOT NULL AND decided_at IS NOT NULL)', name='ck_plan_submission_decision_complete'),
    sa.ForeignKeyConstraint(['decided_by_id'], ['users.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['plan_id'], ['mitigation_plans.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['submitted_by_id'], ['users.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_plan_submissions_plan_id'), 'plan_submissions', ['plan_id'], unique=False)

    op.add_column('mitigation_plans', sa.Column('created_by_id', sa.Integer(), nullable=True))
    op.add_column('mitigation_plans', sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False))
    op.create_foreign_key(CREATED_BY_FK, 'mitigation_plans', 'users', ['created_by_id'], ['id'], ondelete='RESTRICT')
    op.create_index(op.f('ix_mitigation_plans_responsible_id'), 'mitigation_plans', ['responsible_id'], unique=False)
    # CASCADE → RESTRICT: plan to historia postępowania z ryzykiem.
    op.drop_constraint(RISK_FK, 'mitigation_plans', type_='foreignkey')
    op.create_foreign_key(RISK_FK, 'mitigation_plans', 'risks', ['risk_id'], ['id'], ondelete='RESTRICT')


def downgrade() -> None:
    op.drop_constraint(RISK_FK, 'mitigation_plans', type_='foreignkey')
    op.create_foreign_key(RISK_FK, 'mitigation_plans', 'risks', ['risk_id'], ['id'], ondelete='CASCADE')
    op.drop_index(op.f('ix_mitigation_plans_responsible_id'), table_name='mitigation_plans')
    op.drop_constraint(CREATED_BY_FK, 'mitigation_plans', type_='foreignkey')
    op.drop_column('mitigation_plans', 'created_at')
    op.drop_column('mitigation_plans', 'created_by_id')

    # Zgłoszenia wykonania znikają razem z tabelą; status planu wraca do starego cyklu.
    op.drop_index(op.f('ix_plan_submissions_plan_id'), table_name='plan_submissions')
    op.drop_table('plan_submissions')
    _swap_status_type(OLD_VALUES, DOWNGRADE_MAP, "PLANNED")
