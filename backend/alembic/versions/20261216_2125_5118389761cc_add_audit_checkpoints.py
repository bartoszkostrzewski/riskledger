"""add audit checkpoints

Punkty kontrolne łańcucha audit logu ze znacznikiem czasu RFC 3161. Tabela tylko do dopisywania – trigger
odrzuca UPDATE, DELETE i TRUNCATE, jak w audit_log. Kolumna audit_log.action dostaje 30 znaków na nazwę
zdarzenia „audit_checkpoint_created”.

Revision ID: 5118389761cc
Revises: 3926654d9e99
Create Date: 2026-12-16 21:25:23.891427
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = '5118389761cc'
down_revision: str | None = '3926654d9e99'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('audit_checkpoints',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('last_entry_id', sa.Integer(), nullable=True),
    sa.Column('chain_hash', sa.String(length=64), nullable=False),
    sa.Column('entries', sa.Integer(), nullable=False),
    sa.Column('hash_version', sa.SmallInteger(), nullable=False),
    sa.Column('status', sa.Enum('TIMESTAMPED', 'TSA_FAILED', name='checkpoint_status', native_enum=False, length=20), nullable=False),
    sa.Column('tsa_url', sa.String(length=500), nullable=False),
    sa.Column('tsa_response', sa.LargeBinary(), nullable=True),
    sa.Column('gen_time', sa.DateTime(timezone=True), nullable=True),
    sa.Column('tsa_name', sa.String(length=500), nullable=True),
    sa.Column('error', sa.Text(), nullable=True),
    sa.CheckConstraint("(status = 'TIMESTAMPED' AND tsa_response IS NOT NULL AND gen_time IS NOT NULL) OR (status = 'TSA_FAILED' AND tsa_response IS NULL AND gen_time IS NULL AND error IS NOT NULL)", name='ck_audit_checkpoint_status'),
    sa.PrimaryKeyConstraint('id')
    )
    # Nazwy akcji są zapisane jako VARCHAR (enum bez typu w Postgresie), więc wydłużenie nie przepisuje danych.
    op.alter_column('audit_log', 'action', existing_type=sa.VARCHAR(length=20), type_=sa.VARCHAR(length=30),
                    existing_nullable=False)
    op.execute("""
        CREATE FUNCTION audit_checkpoints_reject_change() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'audit_checkpoints jest tylko do dopisywania: % jest zabronione', TG_OP
                USING ERRCODE = 'insufficient_privilege';
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER audit_checkpoints_append_only
        BEFORE UPDATE OR DELETE ON audit_checkpoints
        FOR EACH ROW EXECUTE FUNCTION audit_checkpoints_reject_change()
    """)
    # Trigger wierszowy nie łapie TRUNCATE – potrzebny osobny, jak w audit_log.
    op.execute("""
        CREATE TRIGGER audit_checkpoints_no_truncate
        BEFORE TRUNCATE ON audit_checkpoints
        FOR EACH STATEMENT EXECUTE FUNCTION audit_checkpoints_reject_change()
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER audit_checkpoints_no_truncate ON audit_checkpoints")
    op.execute("DROP TRIGGER audit_checkpoints_append_only ON audit_checkpoints")
    op.execute("DROP FUNCTION audit_checkpoints_reject_change()")
    op.drop_table('audit_checkpoints')
    # audit_log.action zostaje VARCHAR(30): wpisów „audit_checkpoint_created” nie wolno usunąć (dziennik jest tylko
    # do dopisywania), więc skrócenie kolumny mogłoby się nie powieść, a dłuższa kolumna niczego nie psuje.
