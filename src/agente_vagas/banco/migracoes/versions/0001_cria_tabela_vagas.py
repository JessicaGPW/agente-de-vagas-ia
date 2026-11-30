"""Cria a tabela de vagas.

Revision ID: 0001
Revises:
Create Date: 2026-11-28
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "vagas",
        sa.Column("chave_unica", sa.String(64), primary_key=True),
        sa.Column("fonte", sa.String(50), nullable=False),
        sa.Column("id_externo", sa.String(200), nullable=False),
        sa.Column("titulo", sa.String(300), nullable=False),
        sa.Column("empresa", sa.String(200), nullable=False),
        sa.Column("local", sa.String(200)),
        sa.Column("modalidade", sa.String(20), nullable=False),
        sa.Column("descricao", sa.Text, nullable=False),
        sa.Column("url", sa.String(500), nullable=False),
        sa.Column("primeira_vez_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ultima_vez_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ativa", sa.Boolean, nullable=False),
        sa.Column("passou_filtro", sa.Boolean, nullable=False),
        sa.Column("motivo_descarte", sa.String(200)),
    )
    op.create_index("ix_vagas_fonte", "vagas", ["fonte"])
    op.create_index("ix_vagas_ultima_vez_em", "vagas", ["ultima_vez_em"])
    op.create_index("ix_vagas_ativa", "vagas", ["ativa"])
    op.create_index("ix_vagas_passou_filtro", "vagas", ["passou_filtro"])


def downgrade() -> None:
    op.drop_table("vagas")
