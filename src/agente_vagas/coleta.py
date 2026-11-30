"""Monta os conectores ativos, sempre com o cliente de rede restrita do Coletor.

As empresas acompanhadas ficam em config/empresas.toml (cada pessoa edita a sua lista).
"""

import tomllib
from pathlib import Path

from agente_vagas.conectores.base import Conector
from agente_vagas.conectores.inhire import ConectorInHire
from agente_vagas.config import obter_configuracao
from agente_vagas.seguranca.rede import carregar_dominios, cliente_restrito

USER_AGENT = "agente-vagas/0.1 (uso pessoal; coleta 1x/dia)"


def carregar_empresas(arquivo: Path) -> list[dict[str, str]]:
    """Lê a lista [[inhire]] de config/empresas.toml (tenant e nome da empresa)."""
    with arquivo.open("rb") as f:
        dados = tomllib.load(f)
    empresas = dados.get("inhire", [])
    if not isinstance(empresas, list):
        raise ValueError("config/empresas.toml: use blocos [[inhire]].")
    return [{"tenant": str(e["tenant"]), "empresa": str(e.get("empresa", ""))} for e in empresas]


def conectores_ativos() -> list[Conector]:
    config = obter_configuracao()
    permitidos = carregar_dominios(config.arquivo_dominios, "coletor")
    cliente = cliente_restrito(permitidos, user_agent=USER_AGENT)
    return [
        ConectorInHire(e["tenant"], cliente, empresa=e["empresa"] or None)
        for e in carregar_empresas(config.arquivo_empresas)
    ]
