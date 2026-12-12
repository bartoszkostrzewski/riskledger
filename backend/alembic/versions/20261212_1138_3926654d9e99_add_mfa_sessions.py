"""add mfa sessions

Sesje Keycloaka potwierdzone drugim składnikiem: tokeny odnowione w tle nie mają już `otp` w `amr`.

Revision ID: 3926654d9e99
Revises: 08536648b181
Create Date: 2026-12-12 11:38:47.910626
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = '3926654d9e99'
down_revision: str | None = '08536648b181'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('mfa_sessions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('session_id', sa.String(length=255), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('auth_time', sa.BigInteger(), nullable=False),
    sa.Column('verified_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('session_id', 'user_id', name='uq_mfa_session')
    )
    op.create_index(op.f('ix_mfa_sessions_user_id'), 'mfa_sessions', ['user_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_mfa_sessions_user_id'), table_name='mfa_sessions')
    op.drop_table('mfa_sessions')
