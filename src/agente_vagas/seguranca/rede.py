"""Camada 2: rede restrita.

Cada agente recebe um cliente HTTP que só aceita os domínios da sua lista em
config/dominios_permitidos.toml. Exige HTTPS. Se um texto malicioso de uma vaga
tentar levar o agente a outro site, a requisição é bloqueada antes de sair.
"""

import json
import tomllib
from pathlib import Path
from typing import Any

import httpx

# Maior resposta aceita de um site (5 MB). Uma lista de vagas real tem poucos KB;
# uma resposta gigante seria defeito ou ataque para travar o computador.
LIMITE_RESPOSTA_BYTES = 5 * 1024 * 1024


class DominioNaoPermitido(Exception):
    pass


class RespostaGrandeDemais(Exception):
    pass


def carregar_dominios(arquivo: Path, agente: str) -> frozenset[str]:
    with arquivo.open("rb") as f:
        dados = tomllib.load(f)
    lista = dados.get("agentes", {}).get(agente)
    if lista is None:
        raise KeyError(f"Agente '{agente}' não está em {arquivo.name}.")
    return frozenset(d.lower() for d in lista)


def verificar_destino(
    esquema: str, host: str | None, porta: int | None, permitidos: frozenset[str]
) -> None:
    """Barra qualquer destino fora da lista. Usado por todos os clientes HTTP do projeto."""
    host = (host or "").lower()
    if esquema != "https":
        raise DominioNaoPermitido(f"Somente HTTPS é permitido (recebido: {esquema}).")
    if host not in permitidos:
        raise DominioNaoPermitido(f"Domínio '{host}' fora da lista permitida.")
    if porta not in (None, 443):
        raise DominioNaoPermitido(f"Porta {porta} não permitida (só a 443).")


def _verificar(requisicao: httpx.Request, permitidos: frozenset[str]) -> None:
    url = requisicao.url
    verificar_destino(url.scheme, url.host, url.port, permitidos)


def cliente_restrito(
    permitidos: frozenset[str],
    *,
    timeout: float = 20.0,
    user_agent: str = "agente-vagas/0.1",
    transporte: httpx.BaseTransport | None = None,
) -> httpx.Client:
    """Cliente HTTP que bloqueia qualquer domínio fora da lista, inclusive em redirecionamentos."""

    def gancho(requisicao: httpx.Request) -> None:
        _verificar(requisicao, permitidos)

    return httpx.Client(
        timeout=timeout,
        follow_redirects=True,  # cada redirecionamento passa pelo gancho de novo
        headers={"User-Agent": user_agent},
        event_hooks={"request": [gancho]},
        transport=transporte,  # usado nos testes para simular a internet
        # Não lê proxy, .netrc nem certificados de variáveis de ambiente: um programa
        # malicioso no computador não consegue desviar o tráfego só criando uma variável.
        trust_env=False,
    )


def _ler_com_limite(resposta: httpx.Response, url: str, limite: int) -> bytes:
    partes: list[bytes] = []
    total = 0
    for parte in resposta.iter_bytes():
        total += len(parte)
        if total > limite:
            raise RespostaGrandeDemais(f"Resposta de {url} passou de {limite} bytes.")
        partes.append(parte)
    return b"".join(partes)


def enviar_json(
    cliente: httpx.Client,
    url: str,
    corpo: dict[str, Any],
    *,
    headers: dict[str, str] | None = None,
    limite: int = LIMITE_RESPOSTA_BYTES,
) -> Any:
    """POST com corpo JSON; para de baixar se a resposta passar do limite."""
    with cliente.stream("POST", url, json=corpo, headers=headers) as resposta:
        resposta.raise_for_status()
        conteudo = _ler_com_limite(resposta, url, limite)
    return json.loads(conteudo)


def obter_json(
    cliente: httpx.Client,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    limite: int = LIMITE_RESPOSTA_BYTES,
) -> Any:
    """GET que para de baixar se a resposta passar do limite, e devolve o JSON."""
    with cliente.stream("GET", url, headers=headers) as resposta:
        resposta.raise_for_status()
        conteudo = _ler_com_limite(resposta, url, limite)
    return json.loads(conteudo)
