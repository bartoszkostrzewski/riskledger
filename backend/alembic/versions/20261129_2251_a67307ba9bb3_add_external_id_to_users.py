"""add external id to users

Identyfikator konta w Keycloaku (sub). Ograniczenie UNIQUE nazwane, żeby downgrade mógł je usunąć.

Revision ID: a67307ba9bb3
Revises: 7a6f8af3c316
Create Date: 2026-11-29 22:51:08.952260
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = 'a67307ba9bb3'
down_revision: str | None = '7a6f8af3c316'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('users', sa.Column('external_id', sa.String(length=255), nullable=True))
    op.create_unique_constraint('uq_users_external_id', 'users', ['external_id'])


def downgrade() -> None:
    op.drop_constraint('uq_users_external_id', 'users', type_='unique')
    op.drop_column('users', 'external_id')
