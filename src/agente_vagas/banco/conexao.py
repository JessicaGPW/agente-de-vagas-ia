"""Conexão com o banco a partir do DATABASE_URL do .env."""

from pathlib import Path

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

MIGRACOES = Path(__file__).resolve().parent / "migracoes"


def normalizar_url(url: str) -> str:
    """'postgresql://' vira 'postgresql+psycopg://' (driver psycopg 3)."""
    if url.startswith("postgres://"):
        url = "postgresql://" + url.removeprefix("postgres://")
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url.removeprefix("postgresql://")
    return url


def criar_engine(url: str) -> Engine:
    return create_engine(normalizar_url(url), pool_pre_ping=True)


def fabrica_de_sessoes(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(engine, expire_on_commit=False)


def atualizar_estrutura(engine: Engine) -> None:
    """Aplica todas as migrações pendentes (equivale a `alembic upgrade head`)."""
    from alembic import command
    from alembic.config import Config

    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRACOES))
    with engine.begin() as conexao:
        cfg.attributes["connection"] = conexao
        command.upgrade(cfg, "head")
