"""Marca quando a vaga já foi alertada no Telegram, para não avisar duas vezes (ADR-0020).

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-29
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("vagas") as tabela:
        tabela.add_column(sa.Column("alertado_em", sa.DateTime(timezone=True)))


def downgrade() -> None:
    with op.batch_alter_table("vagas") as tabela:
        tabela.drop_column("alertado_em")
