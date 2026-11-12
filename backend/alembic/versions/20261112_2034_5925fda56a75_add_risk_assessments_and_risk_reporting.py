"""add risk assessments and risk reporting

Revision ID: 5925fda56a75
Revises: 8f0a5f6560df
Create Date: 2026-11-12 20:34:21.992064
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = '5925fda56a75'
down_revision: str | None = '8f0a5f6560df'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

REPORTED_BY_FK = "risks_reported_by_id_fkey"

# Ocena to para (P, S): obie wartości albo żadna. Zgłoszenie od właściciela aktywa nie ma jeszcze oceny.
NEW_RISK_CHECKS = {
    # Jawne IS NOT NULL: dla (3, NULL) samo BETWEEN dałoby NULL, a CHECK przepuszcza NULL jak prawdę.
    "ck_risk_inherent": "(likelihood IS NULL AND impact IS NULL) OR (likelihood IS NOT NULL AND impact IS NOT NULL "
                        "AND likelihood BETWEEN 1 AND 5 AND impact BETWEEN 1 AND 5)",
    "ck_risk_residual": "(residual_likelihood IS NULL AND residual_impact IS NULL) OR "
                        "(residual_likelihood IS NOT NULL AND residual_impact IS NOT NULL "
                        "AND residual_likelihood BETWEEN 1 AND 5 AND residual_impact BETWEEN 1 AND 5)",
    "ck_risk_residual_after_inherent": "residual_likelihood IS NULL OR likelihood IS NOT NULL",
}
OLD_RISK_CHECKS = {
    "ck_risk_likelihood": "likelihood BETWEEN 1 AND 5",
    "ck_risk_impact": "impact BETWEEN 1 AND 5",
    "ck_risk_res_l": "residual_likelihood IS NULL OR residual_likelihood BETWEEN 1 AND 5",
    "ck_risk_res_i": "residual_impact IS NULL OR residual_impact BETWEEN 1 AND 5",
}


def upgrade() -> None:
    op.create_table('risk_assessments',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('risk_id', sa.Integer(), nullable=False),
    sa.Column('likelihood', sa.Integer(), nullable=False),
    sa.Column('impact', sa.Integer(), nullable=False),
    sa.Column('residual_likelihood', sa.Integer(), nullable=True),
    sa.Column('residual_impact', sa.Integer(), nullable=True),
    sa.Column('rationale', sa.Text(), nullable=True),
    sa.Column('assessed_by_id', sa.Integer(), nullable=False),
    sa.Column('assessed_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('(residual_likelihood IS NULL AND residual_impact IS NULL) OR (residual_likelihood IS NOT NULL AND residual_impact IS NOT NULL AND residual_likelihood BETWEEN 1 AND 5 AND residual_impact BETWEEN 1 AND 5)', name='ck_risk_assessment_residual'),
    sa.CheckConstraint('likelihood BETWEEN 1 AND 5 AND impact BETWEEN 1 AND 5', name='ck_risk_assessment_inherent'),
    sa.ForeignKeyConstraint(['assessed_by_id'], ['users.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['risk_id'], ['risks.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_risk_assessments_risk_id'), 'risk_assessments', ['risk_id'], unique=False)

    op.add_column('risks', sa.Column('description', sa.Text(), nullable=True))
    # Typ treatment_strategy już istnieje (kolumna `treatment`) – nie tworzymy go drugi raz.
    op.add_column('risks', sa.Column('proposed_treatment', postgresql.ENUM(
        'MITIGATE', 'ACCEPT', 'TRANSFER', 'AVOID', name='treatment_strategy', create_type=False,
    ), nullable=True))
    op.add_column('risks', sa.Column('reported_by_id', sa.Integer(), nullable=True))
    op.create_foreign_key(REPORTED_BY_FK, 'risks', 'users', ['reported_by_id'], ['id'], ondelete='RESTRICT')
    op.create_index(op.f('ix_risks_risk_owner_id'), 'risks', ['risk_owner_id'], unique=False)

    # Alembic nie wykrywa zmian CHECK – podmiana ręczna, zgodnie z modelem.
    for name in OLD_RISK_CHECKS:
        op.drop_constraint(name, 'risks', type_='check')
    op.alter_column('risks', 'likelihood', existing_type=sa.INTEGER(), nullable=True)
    op.alter_column('risks', 'impact', existing_type=sa.INTEGER(), nullable=True)
    for name, condition in NEW_RISK_CHECKS.items():
        op.create_check_constraint(name, 'risks', condition)


def downgrade() -> None:
    # Uwaga: wymaga, żeby każde ryzyko miało ocenę (stary schemat nie dopuszczał zgłoszeń bez oceny).
    # Celowo nie usuwamy takich ryzyk automatycznie – downgrade zatrzyma się na NOT NULL.
    for name in NEW_RISK_CHECKS:
        op.drop_constraint(name, 'risks', type_='check')
    op.alter_column('risks', 'impact', existing_type=sa.INTEGER(), nullable=False)
    op.alter_column('risks', 'likelihood', existing_type=sa.INTEGER(), nullable=False)
    for name, condition in OLD_RISK_CHECKS.items():
        op.create_check_constraint(name, 'risks', condition)

    op.drop_index(op.f('ix_risks_risk_owner_id'), table_name='risks')
    op.drop_constraint(REPORTED_BY_FK, 'risks', type_='foreignkey')
    op.drop_column('risks', 'reported_by_id')
    # Typ treatment_strategy zostaje: używa go kolumna `treatment`.
    op.drop_column('risks', 'proposed_treatment')
    op.drop_column('risks', 'description')
    op.drop_index(op.f('ix_risk_assessments_risk_id'), table_name='risk_assessments')
    op.drop_table('risk_assessments')
