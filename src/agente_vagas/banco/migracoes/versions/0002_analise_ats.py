"""Guarda a análise ATS de cada vaga (Etapa 4, ADR-0014).

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-29
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("vagas") as tabela:
        tabela.add_column(sa.Column("nota_ats", sa.Integer))
        tabela.add_column(sa.Column("analise_ats", sa.Text))  # JSON cifrado (Fernet)
        tabela.add_column(sa.Column("versao_perfil", sa.String(32)))
        tabela.add_column(sa.Column("analisado_em", sa.DateTime(timezone=True)))
        tabela.create_index("ix_vagas_nota_ats", ["nota_ats"])


def downgrade() -> None:
    with op.batch_alter_table("vagas") as tabela:
        tabela.drop_index("ix_vagas_nota_ats")
        for coluna in ("analisado_em", "versao_perfil", "analise_ats", "nota_ats"):
            tabela.drop_column(coluna)
