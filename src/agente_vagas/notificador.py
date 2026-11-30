"""Notificador: alertas e resumo diário no Telegram, só para o chat da pessoa usuária (Etapa 6).

Segurança (ADR-0020):
- Só fala com `api.telegram.org` (lista `notificador`) e só com o TELEGRAM_CHAT_ID do .env.
- A mensagem leva título, empresa, nota e link da vaga. Nunca dados pessoais nem a
  análise da IA (que fala da carreira da pessoa usuária e fica cifrada no banco).
- Texto puro (sem Markdown/HTML): um título de vaga não consegue formatar a mensagem
  nem esconder um link.
- O token do bot vai na URL (exigência do Telegram). Por isso nenhum erro daqui carrega
  a URL: a mensagem é trocada por uma genérica e a causa original é descartada.
"""

from dataclasses import dataclass

import httpx

from agente_vagas.seguranca.rede import enviar_json, obter_json
from agente_vagas.seguranca.texto_externo import limpar

API = "https://api.telegram.org"
LIMITE_MENSAGEM = 4000  # o Telegram aceita até 4096 caracteres


class ErroNotificacao(Exception):
    """Falha ao falar com o Telegram (a mensagem nunca contém o token)."""


@dataclass(frozen=True)
class VagaNotificada:
    codigo: str
    titulo: str
    empresa: str
    nota: int
    url: str


class Telegram:
    def __init__(self, cliente: httpx.Client, token: str, chat_id: str) -> None:
        self._cliente = cliente
        self._token = token
        self._chat_id = chat_id

    def _url(self, metodo: str) -> str:
        return f"{API}/bot{self._token}/{metodo}"

    def enviar(self, texto: str) -> None:
        corpo = {
            "chat_id": self._chat_id,
            "text": limpar(texto, LIMITE_MENSAGEM),
            "link_preview_options": {"is_disabled": True},
        }
        try:
            resposta = enviar_json(self._cliente, self._url("sendMessage"), corpo)
        except httpx.HTTPStatusError as erro:
            codigo = erro.response.status_code
            motivo = {
                401: "o TELEGRAM_BOT_TOKEN foi recusado",
                400: "o TELEGRAM_CHAT_ID não existe ou você ainda não falou com o bot",
                403: "o bot foi bloqueado no seu Telegram",
            }.get(codigo, f"HTTP {codigo}")
            raise ErroNotificacao(f"Telegram recusou a mensagem: {motivo}.") from None
        except Exception:  # qualquer outro erro pode citar a URL, que tem o token
            raise ErroNotificacao("Sem conexão com o Telegram.") from None
        if not isinstance(resposta, dict) or resposta.get("ok") is not True:
            raise ErroNotificacao("O Telegram não confirmou o envio.")

    def chats_recentes(self) -> list[tuple[str, str]]:
        """(id, nome) de quem mandou mensagem ao bot: ajuda a achar o TELEGRAM_CHAT_ID."""
        try:
            dados = obter_json(self._cliente, self._url("getUpdates"))
        except httpx.HTTPStatusError as erro:
            raise ErroNotificacao(
                f"Telegram recusou o pedido (HTTP {erro.response.status_code})."
            ) from None
        except Exception:  # qualquer outro erro pode citar a URL, que tem o token
            raise ErroNotificacao("Sem conexão com o Telegram.") from None
        chats: dict[str, str] = {}
        for item in dados.get("result", []) if isinstance(dados, dict) else []:
            chat = (item.get("message") or {}).get("chat") or {}
            if "id" in chat:
                nome = chat.get("first_name") or chat.get("title") or ""
                chats[str(chat["id"])] = limpar(str(nome), 60)
        return list(chats.items())


def mensagem_alerta(vaga: VagaNotificada) -> str:
    return (
        f"Vaga muito boa: nota {vaga.nota}\n"
        f"{limpar(vaga.titulo, 200)} | {limpar(vaga.empresa, 100)}\n"
        f"{limpar(vaga.url, 300)}\n"
        f"Gerar CV: python -m agente_vagas cv {vaga.codigo}"
    )


@dataclass(frozen=True)
class ResumoDia:
    novas: int
    analisadas: int
    suspeitas_novas: int
    na_lista: int  # vagas ativas com nota mínima ou mais
    melhores: list[VagaNotificada]
    custo_usd: float | None
    avisos: list[str]


def mensagem_resumo(r: ResumoDia, nota_minima: int) -> str:
    linhas = [
        "Resumo do dia",
        f"{r.novas} vaga(s) nova(s), {r.analisadas} analisada(s), "
        f"{r.suspeitas_novas} suspeita(s) nova(s).",
        f"Na sua lista (nota {nota_minima}+): {r.na_lista}.",
    ]
    if r.melhores:
        linhas.append("\nMelhores de hoje:")
        for v in r.melhores:
            linhas.append(
                f"{v.nota}  [{v.codigo}] {limpar(v.titulo, 120)} | {limpar(v.empresa, 60)}"
            )
    if r.custo_usd is not None:
        linhas.append(f"\nCusto da IA hoje: US$ {r.custo_usd:.4f}")
    for aviso in r.avisos:
        linhas.append(f"! {aviso}")
    return "\n".join(linhas)
