"""add asset dependencies

Zależności aktywów: aktywo wspierające wspiera aktywo podstawowe i dziedziczy jego oceny CIA.

Revision ID: 08536648b181
Revises: 8d79eab93525
Create Date: 2026-11-30 20:43:11.764545
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = '08536648b181'
down_revision: str | None = '8d79eab93525'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('asset_dependencies',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('supporting_asset_id', sa.Integer(), nullable=False),
    sa.Column('primary_asset_id', sa.Integer(), nullable=False),
    sa.Column('created_by_id', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('supporting_asset_id <> primary_asset_id', name='ck_asset_dependency_not_self'),
    sa.ForeignKeyConstraint(['created_by_id'], ['users.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['primary_asset_id'], ['assets.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['supporting_asset_id'], ['assets.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('supporting_asset_id', 'primary_asset_id', name='uq_asset_dependency')
    )
    op.create_index(op.f('ix_asset_dependencies_primary_asset_id'), 'asset_dependencies', ['primary_asset_id'], unique=False)
    op.create_index(op.f('ix_asset_dependencies_supporting_asset_id'), 'asset_dependencies', ['supporting_asset_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_asset_dependencies_supporting_asset_id'), table_name='asset_dependencies')
    op.drop_index(op.f('ix_asset_dependencies_primary_asset_id'), table_name='asset_dependencies')
    op.drop_table('asset_dependencies')
