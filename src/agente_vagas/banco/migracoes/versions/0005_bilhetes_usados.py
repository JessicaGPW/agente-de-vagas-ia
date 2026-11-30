"""Registro persistente dos bilhetes de aprovação já usados (ADR-0021).

Revision ID: 0005
Revises: 0004
Create Date: 2026-11-30
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "bilhetes_usados",
        sa.Column("nonce", sa.String(64), primary_key=True),
        sa.Column("usado_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expira_em", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("bilhetes_usados")
