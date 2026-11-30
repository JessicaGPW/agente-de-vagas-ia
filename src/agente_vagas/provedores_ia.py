"""Provedores de IA usados pelos agentes (análise ATS e redator de CV).

Segurança e custo:
- Rede restrita: os dois provedores (Anthropic direto ou OpenRouter, ADR-0015) passam
  pelo mesmo bloqueio de domínios dos outros agentes. Cada agente usa a sua lista.
- Resposta sempre em formato fixo (JSON com esquema), validada por quem pediu.
- O OpenRouter recebe `data_collection: deny`: só provedores que não guardam os dados.
"""

import re
from dataclasses import dataclass
from typing import Any, Literal, Protocol

import anthropic
import httpx
import httpx2
from pydantic import BaseModel, ValidationError

from agente_vagas.seguranca.rede import enviar_json, verificar_destino

# Preço por milhão de tokens (entrada, saída), para estimar o custo da rodada.
PRECOS_USD_POR_MILHAO = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
    "anthropic/claude-haiku-5.5": (0.10, 0.50),
    "anthropic/claude-sonnet-5.5": (2.00, 10.00),
}

Esforco = Literal["low", "medium", "high"]


class ErroResposta(Exception):
    """A IA recusou ou não devolveu uma resposta válida para este pedido."""


class ErroProvedor(Exception):
    """Falha ao falar com o provedor de IA. `fatal`: não adianta tentar de novo agora."""

    def __init__(self, mensagem: str, *, fatal: bool) -> None:
        super().__init__(mensagem)
        self.fatal = fatal


@dataclass(frozen=True)
class Pedido:
    sistema: str  # instruções fixas (vão em cache na Anthropic)
    conteudo: str  # o que muda a cada chamada (ex.: o texto da vaga)
    esquema: dict[str, Any]  # formato JSON exigido na resposta
    nome_esquema: str
    esforco: Esforco = "low"
    max_tokens: int = 8000


@dataclass(frozen=True)
class RespostaIA:
    texto: str
    tokens_entrada: int
    tokens_saida: int


class Provedor(Protocol):
    modelo: str

    def pedir(self, pedido: Pedido) -> RespostaIA: ...


def validar_json[M: BaseModel](texto: str, modelo: type[M], erro: str) -> M:
    """Confere a resposta da IA contra o formato esperado; fora dele, `ErroResposta(erro)`."""
    # Alguns modelos cercam o JSON com ```json ... ```; tiramos a cerca antes de validar.
    texto = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", texto)
    try:
        return modelo.model_validate_json(texto)
    except ValidationError as e:
        raise ErroResposta(erro) from e


def cliente_anthropic(
    chave: str,
    permitidos: frozenset[str],
    *,
    transporte: httpx2.BaseTransport | None = None,
) -> anthropic.Anthropic:
    """Cliente oficial da Anthropic, mas preso à lista de domínios permitidos."""

    def gancho(requisicao: httpx2.Request) -> None:
        url = requisicao.url
        verificar_destino(url.scheme, url.host, url.port, permitidos)

    http = anthropic.DefaultHttpxClient(
        event_hooks={"request": [gancho]},
        trust_env=False,  # não aceita proxy de variável de ambiente (ver seguranca/rede.py)
        follow_redirects=False,
        transport=transporte,
    )
    return anthropic.Anthropic(api_key=chave, http_client=http, max_retries=2)


class ProvedorAnthropic:
    """API da Anthropic direto (SDK oficial)."""

    def __init__(self, cliente: anthropic.Anthropic, modelo: str) -> None:
        self._cliente = cliente
        self.modelo = modelo

    def pedir(self, pedido: Pedido) -> RespostaIA:
        try:
            resposta = self._cliente.messages.create(
                model=self.modelo,
                max_tokens=pedido.max_tokens,
                output_config={
                    "effort": pedido.esforco,
                    "format": {"type": "json_schema", "schema": pedido.esquema},
                },
                # As instruções se repetem entre chamadas: ficam no começo e em cache.
                system=[
                    {"type": "text", "text": pedido.sistema, "cache_control": {"type": "ephemeral"}}
                ],
                messages=[{"role": "user", "content": pedido.conteudo}],
            )
        except anthropic.AuthenticationError as erro:
            raise ErroProvedor("A ANTHROPIC_API_KEY foi recusada.", fatal=True) from erro
        except anthropic.APIError as erro:
            motivo = f"Anthropic indisponível ({type(erro).__name__})."
            raise ErroProvedor(motivo, fatal=False) from erro
        if resposta.stop_reason == "refusal":
            raise ErroResposta("A IA recusou o pedido.")
        if resposta.stop_reason == "max_tokens":
            raise ErroResposta("A IA não devolveu uma resposta completa.")
        texto = next((b.text for b in resposta.content if b.type == "text"), "")
        uso = resposta.usage
        entrada = (
            uso.input_tokens
            + (uso.cache_read_input_tokens or 0)
            + (uso.cache_creation_input_tokens or 0)
        )
        return RespostaIA(texto, entrada, uso.output_tokens)


class ProvedorOpenRouter:
    """OpenRouter (ADR-0015): intermediário que repassa o pedido ao modelo escolhido.

    `data_collection: deny` pede ao OpenRouter que só use provedores que não guardam
    nem treinam com os dados enviados.
    """

    URL = "https://openrouter.ai/api/v1/chat/completions"

    def __init__(self, cliente: httpx.Client, chave: str, modelo: str) -> None:
        self._cliente = cliente
        self._chave = chave
        self.modelo = modelo

    def pedir(self, pedido: Pedido) -> RespostaIA:
        corpo = {
            "model": self.modelo,
            "max_tokens": pedido.max_tokens,
            "messages": [
                {"role": "system", "content": pedido.sistema},
                {"role": "user", "content": pedido.conteudo},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": pedido.nome_esquema,
                    "strict": True,
                    "schema": pedido.esquema,
                },
            },
            "provider": {"data_collection": "deny", "require_parameters": True},
        }
        cabecalhos = {"Authorization": f"Bearer {self._chave}", "X-Title": "agente-vagas"}
        try:
            dados = enviar_json(self._cliente, self.URL, corpo, headers=cabecalhos)
        except httpx.HTTPStatusError as erro:
            codigo = erro.response.status_code
            mensagens = {
                401: "A OPENROUTER_API_KEY foi recusada.",
                402: "A conta do OpenRouter está sem crédito.",
                400: f"O OpenRouter recusou o pedido. Confira o modelo '{self.modelo}' "
                "em openrouter.ai/models (modelos no .env, ver .env.exemplo).",
                404: f"Modelo '{self.modelo}' não encontrado no OpenRouter. Confira em "
                "openrouter.ai/models (modelos no .env, ver .env.exemplo).",
            }
            if codigo in mensagens:
                raise ErroProvedor(mensagens[codigo], fatal=True) from erro
            raise ErroProvedor(f"OpenRouter indisponível (HTTP {codigo}).", fatal=False) from erro
        except httpx.HTTPError as erro:
            raise ErroProvedor("Sem conexão com o OpenRouter.", fatal=False) from erro

        try:
            escolha = dados["choices"][0]
            mensagem = escolha["message"]
        except (KeyError, IndexError, TypeError) as erro:
            raise ErroResposta("O OpenRouter devolveu uma resposta vazia.") from erro
        motivo = escolha.get("finish_reason")
        if motivo == "content_filter" or mensagem.get("refusal"):
            raise ErroResposta("A IA recusou o pedido.")
        if motivo == "length":
            raise ErroResposta("A IA não devolveu uma resposta completa.")
        uso = dados.get("usage") or {}
        return RespostaIA(
            str(mensagem.get("content") or ""),
            int(uso.get("prompt_tokens") or 0),
            int(uso.get("completion_tokens") or 0),
        )


def custo_estimado_usd(modelo: str, tokens_entrada: int, tokens_saida: int) -> float | None:
    precos = PRECOS_USD_POR_MILHAO.get(modelo)
    if precos is None:
        return None
    return (tokens_entrada * precos[0] + tokens_saida * precos[1]) / 1_000_000
