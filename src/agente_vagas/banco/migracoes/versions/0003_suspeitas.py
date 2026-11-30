"""Guarda os sinais e o trecho de vagas suspeitas (histórico de bloqueios, ADR-0018).

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-29
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("vagas") as tabela:
        tabela.add_column(sa.Column("sinais_suspeitos", sa.String(1000)))
        tabela.add_column(sa.Column("trecho_suspeito", sa.Text))


def downgrade() -> None:
    with op.batch_alter_table("vagas") as tabela:
        tabela.drop_column("trecho_suspeito")
        tabela.drop_column("sinais_suspeitos")
