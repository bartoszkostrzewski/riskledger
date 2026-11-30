"""add risk review dates

Przegląd okresowy ryzyka: termin następnej oceny w ryzyku i w każdym wpisie historii ocen.
Ocenione już ryzyka dostają termin liczony od ostatniej oceny według poziomu (szczątkowego, jeśli jest),
tak jak nowe oceny. Wpisy historii zostają bez terminu – wtedy go nie ustalano.

Revision ID: 8d79eab93525
Revises: 0144e80af1e0
Create Date: 2026-11-30 20:30:58.316465
"""
import calendar
from collections.abc import Sequence
from datetime import date

import sqlalchemy as sa
from alembic import op


revision: str = '8d79eab93525'
down_revision: str | None = '0144e80af1e0'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Kopia reguł z chwili tej migracji (migracja nie może zależeć od kodu, który później się zmieni).
INTERVAL_MONTHS = {"critical": 3, "high": 6, "medium": 12, "low": 12}
DEFAULT_THRESHOLDS = (4, 9, 16)


def _add_months(day: date, months: int) -> date:
    month_index = day.month - 1 + months
    year, month = day.year + month_index // 12, month_index % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def _level(score: int, thresholds: tuple[int, int, int]) -> str:
    for upper, level in zip(thresholds, ("low", "medium", "high"), strict=True):
        if score <= upper:
            return level
    return "critical"


def _backfill() -> None:
    conn = op.get_bind()
    row = conn.execute(sa.text(
        "SELECT low_max, medium_max, high_max FROM risk_settings WHERE status = 'APPROVED' "
        "ORDER BY version DESC LIMIT 1"
    )).first()
    thresholds = tuple(row) if row else DEFAULT_THRESHOLDS
    risks = conn.execute(sa.text(
        "SELECT r.id, r.likelihood, r.impact, r.residual_likelihood, r.residual_impact, MAX(a.assessed_at) "
        "FROM risks r JOIN risk_assessments a ON a.risk_id = r.id "
        "WHERE r.likelihood IS NOT NULL GROUP BY r.id, r.likelihood, r.impact, r.residual_likelihood, r.residual_impact"
    )).all()
    for risk_id, likelihood, impact, residual_likelihood, residual_impact, assessed_at in risks:
        score = residual_likelihood * residual_impact if residual_likelihood is not None else likelihood * impact
        assessed_on = assessed_at.date() if hasattr(assessed_at, "date") else date.fromisoformat(str(assessed_at)[:10])
        due = _add_months(assessed_on, INTERVAL_MONTHS[_level(score, thresholds)])
        conn.execute(sa.text("UPDATE risks SET next_review_on = :due WHERE id = :id"), {"due": due, "id": risk_id})


def upgrade() -> None:
    op.add_column('risk_assessments', sa.Column('next_review_on', sa.Date(), nullable=True))
    op.add_column('risks', sa.Column('next_review_on', sa.Date(), nullable=True))
    op.create_index(op.f('ix_risks_next_review_on'), 'risks', ['next_review_on'], unique=False)
    _backfill()
    op.create_check_constraint(
        'ck_risk_review_after_assessment', 'risks', 'next_review_on IS NULL OR likelihood IS NOT NULL',
    )


def downgrade() -> None:
    op.drop_constraint('ck_risk_review_after_assessment', 'risks', type_='check')
    op.drop_index(op.f('ix_risks_next_review_on'), table_name='risks')
    op.drop_column('risks', 'next_review_on')
    op.drop_column('risk_assessments', 'next_review_on')
