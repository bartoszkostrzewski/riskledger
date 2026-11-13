"""check residual within inherent

Revision ID: e25587c4a274
Revises: b6483934ea2b
Create Date: 2026-11-13 17:40:00.328965
"""
from collections.abc import Sequence

from alembic import op


revision: str = 'e25587c4a274'
down_revision: str | None = 'b6483934ea2b'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


CONDITION = "residual_likelihood IS NULL OR (residual_likelihood <= likelihood AND residual_impact <= impact)"
CHECKS = {
    "risks": "ck_risk_residual_within_inherent",
    "risk_assessments": "ck_risk_assessment_residual_within_inherent",
}


def upgrade() -> None:
    # Wcześniej API dopuszczało ocenę szczątkową wyższą od nieodłącznej.
    # Bieżąca ocena (risks): błędną ocenę szczątkową czyścimy – pierwotne wartości zostają w historii ocen,
    # a Risk Manager oceni ryzyko ponownie. Bez tego każda zmiana takiego ryzyka łamałaby CHECK.
    op.execute(
        "DO $$ DECLARE ids text; BEGIN "
        f"SELECT string_agg(id::text, ', ') INTO ids FROM risks WHERE NOT ({CONDITION}); "
        "IF ids IS NOT NULL THEN RAISE NOTICE 'Wyczyszczona ocena szczątkowa wyższa od nieodłącznej, ryzyka: %', ids; "
        "END IF; END $$"
    )
    op.execute(f"UPDATE risks SET residual_likelihood = NULL, residual_impact = NULL WHERE NOT ({CONDITION})")
    op.create_check_constraint(CHECKS["risks"], "risks", CONDITION)
    # Historia ocen jest niezmienna: NOT VALID – reguła dla nowych wpisów, bez sprawdzania starych.
    op.execute(f"ALTER TABLE risk_assessments ADD CONSTRAINT {CHECKS['risk_assessments']} CHECK ({CONDITION}) NOT VALID")


def downgrade() -> None:
    for table, name in CHECKS.items():
        op.drop_constraint(name, table, type_="check")
