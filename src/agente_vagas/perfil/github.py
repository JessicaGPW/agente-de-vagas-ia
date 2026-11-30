"""Repositórios públicos do GitHub da pessoa usuária (API oficial, só leitura)."""

import base64
import binascii
import re

import httpx

from agente_vagas.perfil.modelo import PerfilGithub, Repositorio
from agente_vagas.seguranca.rede import obter_json
from agente_vagas.seguranca.texto_externo import limpar

API = "https://api.github.com"
# Regra de nomes do GitHub: letras, números e hífen, até 39 caracteres.
# Validar impede que um "usuário" como "x/../../outra-rota" mude o endereço chamado.
_USUARIO = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
LIMITE_README = 20_000


def _cabecalhos(token: str | None) -> dict[str, str]:
    cabecalhos = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        cabecalhos["Authorization"] = f"Bearer {token}"
    return cabecalhos


def _readme(cliente: httpx.Client, usuario: str, cabecalhos: dict[str, str]) -> str:
    """README do repositório de perfil (usuario/usuario). Vazio se não existir."""
    try:
        dados = obter_json(cliente, f"{API}/repos/{usuario}/{usuario}/readme", headers=cabecalhos)
    except httpx.HTTPStatusError as erro:
        if erro.response.status_code == 404:
            return ""
        raise
    try:
        texto = base64.b64decode(str(dados.get("content", ""))).decode("utf-8", errors="replace")
    except (binascii.Error, ValueError):
        return ""
    return limpar(texto, LIMITE_README)


def buscar_github(cliente: httpx.Client, usuario: str, token: str | None = None) -> PerfilGithub:
    if not _USUARIO.fullmatch(usuario):
        raise ValueError(f"Usuário do GitHub inválido: {usuario!r}")
    cabecalhos = _cabecalhos(token)
    itens = obter_json(
        cliente,
        f"{API}/users/{usuario}/repos?type=owner&sort=pushed&per_page=100",
        headers=cabecalhos,
    )
    repositorios = [
        Repositorio(
            nome=limpar(str(r.get("name", "")), 200),
            descricao=limpar(str(r.get("description") or ""), 1000),
            linguagem=limpar(str(r.get("language") or ""), 50),
            topicos=[limpar(str(t), 50) for t in r.get("topics") or []],
            url=limpar(str(r.get("html_url", "")), 300),
            estrelas=int(r.get("stargazers_count") or 0),
            atualizado_em=limpar(str(r.get("pushed_at") or ""), 30),
        )
        # Forks são cópias de projetos de outras pessoas: não entram (regra 4, verdade).
        for r in itens
        if isinstance(r, dict) and not r.get("fork")
    ]
    return PerfilGithub(
        usuario=usuario,
        readme_perfil=_readme(cliente, usuario, cabecalhos),
        repositorios=repositorios,
    )
