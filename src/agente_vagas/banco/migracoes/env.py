"""Ambiente do Alembic: usa a conexão passada por atualizar_estrutura()."""

from alembic import context

from agente_vagas.banco.modelos import Base

conexao = context.config.attributes.get("connection")
if conexao is None:
    raise RuntimeError("Use: python -m agente_vagas banco atualizar")

context.configure(connection=conexao, target_metadata=Base.metadata, render_as_batch=True)
with context.begin_transaction():
    context.run_migrations()
