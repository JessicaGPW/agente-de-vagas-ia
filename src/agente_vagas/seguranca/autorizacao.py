"""Camada 1: aprovação humana para ações externas.

Uma autorização é um "bilhete" assinado que vale para UMA ação, em UMA vaga,
com UM pacote exato (o CV e as respostas que serão enviados), por no máximo 24
horas (REGRAS.md, regra 3), e só pode ser usado uma vez. Sem bilhete válido, o
Candidator não age. Se o CV ou uma resposta mudar depois da aprovação, o hash
não bate e o bilhete é recusado (ADR-0021).

Assinatura Ed25519 (ADR-0009): existem duas chaves.
- A chave PRIVADA assina. Fica só com o portão de aprovação (o comando que a
  pessoa usuária roda para aprovar), num arquivo próprio em `dados/` e FORA do
  `.env` (ADR-0021): a configuração geral, que todos os agentes leem, não a contém.
- A chave PÚBLICA só confere. É a única que o Candidator recebe.
Assim, mesmo que um agente seja enganado por um texto malicioso de vaga, ele
não consegue fabricar uma autorização: conferir não dá poder de assinar.
"""

import base64
import binascii
import hashlib
import hmac
import json
import secrets
import threading
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Protocol

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from cryptography.hazmat.primitives.serialization import Encoding, PrivateFormat, PublicFormat
from cryptography.hazmat.primitives.serialization import NoEncryption as _SemSenha

PROPOSITO = "agente-vagas/autorizacao/v2"  # impede reaproveitar a assinatura em outro contexto
ACOES_PERMITIDAS = frozenset({"candidatar"})
VALIDADE_MAXIMA = timedelta(hours=24)  # REGRAS.md, regra 3
_TAMANHO_MAXIMO_BILHETE = 2048


class AutorizacaoInvalida(Exception):
    pass


class RegistroDeUso(Protocol):
    """Guarda os bilhetes já usados (no banco: `banco.repositorio.RegistroDeBilhetesNoBanco`).

    `consumir` precisa ser ATÔMICO: verificar e marcar numa operação só. No banco,
    isso é um INSERT numa coluna com restrição UNIQUE; se o INSERT falhar, o
    bilhete já foi usado. Separar "verificar" de "marcar" permitiria que duas
    execuções simultâneas usassem o mesmo bilhete.
    """

    def consumir(self, nonce: str, expira_em: datetime) -> bool:
        """True se o nonce era novo e agora está marcado; False se já tinha sido usado."""
        ...


class RegistroEmMemoria:
    """Só para testes e uso dentro de um único processo.

    Some quando o programa fecha: o Candidator real usa `RegistroDeBilhetesNoBanco`.
    """

    def __init__(self) -> None:
        self._usados: set[str] = set()
        self._trava = threading.Lock()

    def consumir(self, nonce: str, expira_em: datetime) -> bool:
        with self._trava:
            if nonce in self._usados:
                return False
            self._usados.add(nonce)
            return True


@dataclass(frozen=True)
class Autorizacao:
    acao: str
    vaga: str
    pacote: str  # SHA-256 do CV + respostas aprovados
    expira_em: datetime
    nonce: str


def _b64(dados: bytes) -> str:
    return base64.urlsafe_b64encode(dados).decode().rstrip("=")


def _de_b64(texto: str) -> bytes:
    return base64.urlsafe_b64decode(texto + "=" * (-len(texto) % 4))


def gerar_par_de_chaves() -> tuple[str, str]:
    """Devolve (privada, pública) em texto, para o .env."""
    privada = Ed25519PrivateKey.generate()
    bruta_priv = privada.private_bytes(Encoding.Raw, PrivateFormat.Raw, _SemSenha())
    bruta_pub = privada.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    return _b64(bruta_priv), _b64(bruta_pub)


_HASH_VALIDO = frozenset("0123456789abcdef")


def hash_do_pacote(cv: bytes, respostas: Mapping[str, str]) -> str:
    """SHA-256 do que vai ser enviado: o arquivo do CV e as respostas do formulário.

    As respostas entram em JSON canônico (chaves ordenadas), então a mesma pergunta
    com a mesma resposta sempre dá o mesmo hash, e qualquer letra mudada dá outro.
    """
    h = hashlib.sha256()
    h.update(b"cv\0")
    h.update(hashlib.sha256(cv).digest())
    h.update(b"respostas\0")
    h.update(json.dumps(dict(respostas), sort_keys=True, ensure_ascii=False).encode())
    return h.hexdigest()


def _hash_ok(valor: object) -> bool:
    return isinstance(valor, str) and len(valor) == 64 and set(valor) <= _HASH_VALIDO


def ler_chave_privada(arquivo: Path) -> str:
    """Só o portão de aprovação chama isto, no momento de assinar (ADR-0021)."""
    if not arquivo.exists():
        raise ValueError(
            "Chave privada de aprovação não encontrada. Rode "
            "`python -m agente_vagas gerar-chave --tipo autorizacao`."
        )
    return arquivo.read_text(encoding="utf-8").strip()


def _carregar_privada(texto: str) -> Ed25519PrivateKey:
    try:
        return Ed25519PrivateKey.from_private_bytes(_de_b64(texto))
    except (ValueError, binascii.Error) as erro:
        raise ValueError("Chave privada de autorização inválida.") from erro


def _carregar_publica(texto: str) -> Ed25519PublicKey:
    try:
        return Ed25519PublicKey.from_public_bytes(_de_b64(texto))
    except (ValueError, binascii.Error) as erro:
        raise ValueError("Chave pública de autorização inválida.") from erro


def _mensagem(carga: str) -> bytes:
    return f"{PROPOSITO}.{carga}".encode()


def emitir(chave_privada: str, acao: str, vaga: str, pacote: str, validade: timedelta) -> str:
    """Chamado apenas pelo portão de aprovação, quando a pessoa usuária aprova explicitamente.

    `pacote` é o `hash_do_pacote` do CV e das respostas que ela viu na prévia.
    """
    if acao not in ACOES_PERMITIDAS:
        raise ValueError(f"Ação '{acao}' não pode ser autorizada.")
    if not vaga or len(vaga) > 200:
        raise ValueError("Identificador de vaga inválido.")
    if not _hash_ok(pacote):
        raise ValueError("Hash do pacote inválido (use hash_do_pacote).")
    if validade > VALIDADE_MAXIMA:
        raise ValueError("Validade acima do máximo de 24 horas.")
    corpo = {
        "acao": acao,
        "vaga": vaga,
        "pacote": pacote,
        "exp": (datetime.now(UTC) + validade).isoformat(),
        "nonce": secrets.token_urlsafe(16),
    }
    carga = _b64(json.dumps(corpo, separators=(",", ":")).encode())
    assinatura = _b64(_carregar_privada(chave_privada).sign(_mensagem(carga)))
    return f"{carga}.{assinatura}"


def _ler_corpo(carga: str) -> Autorizacao:
    try:
        corpo: Any = json.loads(_de_b64(carga))
        aut = Autorizacao(
            acao=corpo["acao"],
            vaga=corpo["vaga"],
            pacote=corpo["pacote"],
            expira_em=datetime.fromisoformat(corpo["exp"]),
            nonce=corpo["nonce"],
        )
    except (ValueError, KeyError, TypeError, binascii.Error) as erro:
        raise AutorizacaoInvalida("Conteúdo do bilhete inválido.") from erro
    if not all(isinstance(v, str) for v in (aut.acao, aut.vaga, aut.nonce)):
        raise AutorizacaoInvalida("Conteúdo do bilhete inválido.")
    if not _hash_ok(aut.pacote) or not 1 <= len(aut.nonce) <= 64:
        raise AutorizacaoInvalida("Conteúdo do bilhete inválido.")
    if aut.expira_em.tzinfo is None:
        raise AutorizacaoInvalida("Data de validade sem fuso horário.")
    return aut


def validar_e_consumir(
    chave_publica: str,
    bilhete: str,
    acao: str,
    vaga: str,
    pacote: str,
    registro: RegistroDeUso,
) -> Autorizacao:
    """Confere o bilhete e o marca como usado. Qualquer problema: AutorizacaoInvalida.

    `pacote` é o `hash_do_pacote` do que está prestes a ser enviado AGORA. Se for
    diferente do aprovado, nada é enviado.
    """
    publica = _carregar_publica(chave_publica)  # chave errada no .env: erro de configuração
    if len(bilhete) > _TAMANHO_MAXIMO_BILHETE or bilhete.count(".") != 1:
        raise AutorizacaoInvalida("Formato inválido.")
    carga, assinatura = bilhete.split(".")
    try:
        publica.verify(_de_b64(assinatura), _mensagem(carga))
    except (InvalidSignature, binascii.Error, ValueError) as erro:
        raise AutorizacaoInvalida("Assinatura inválida.") from erro

    aut = _ler_corpo(carga)
    if aut.acao != acao or aut.vaga != vaga:
        raise AutorizacaoInvalida("Autorização é para outra ação ou outra vaga.")
    if not hmac.compare_digest(aut.pacote, pacote):
        raise AutorizacaoInvalida(
            "O CV ou as respostas mudaram depois da aprovação. Aprove de novo."
        )
    agora = datetime.now(UTC)
    if agora >= aut.expira_em:
        raise AutorizacaoInvalida("Autorização expirada.")
    if aut.expira_em - agora > VALIDADE_MAXIMA:
        raise AutorizacaoInvalida("Validade acima do máximo permitido.")
    if not registro.consumir(aut.nonce, aut.expira_em):
        raise AutorizacaoInvalida("Autorização já foi usada.")
    return aut
