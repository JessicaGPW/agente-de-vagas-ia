"""Registro dos bilhetes de autorização no banco (ADR-0021, cumpre a ADR-0009).

Faz duas coisas:
1. Uso único de verdade: o bilhete vira uma linha com o `nonce` como chave primária.
   Se dois processos (a rotina e um comando seu) tentarem usar o mesmo bilhete, o
   banco aceita só o primeiro INSERT. O registro em memória não via o outro processo.
2. Trilha de auditoria: quando foi aprovado, quando foi usado, o que foi aprovado
   (cifrado) e se o envio deu certo. Se algo sair errado, dá para provar o que você
   aprovou.
"""

import json
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from agente_vagas.banco.modelos import BilheteUsado
from agente_vagas.seguranca.autorizacao import Autorizacao
from agente_vagas.seguranca.cripto import Cofre

RESULTADOS = frozenset({"enviado", "falhou"})


@dataclass(frozen=True)
class EntradaAuditoria:
    acao: str
    vaga: str
    pacote: str
    emitido_em: datetime
    usado_em: datetime
    resultado: str | None


class RegistroNoBanco:
    """Implementa `RegistroDeUso` com INSERT atômico e guarda a auditoria cifrada."""

    def __init__(self, sessoes: sessionmaker[Session], cofre: Cofre) -> None:
        self._sessoes = sessoes
        self._cofre = cofre

    def consumir(self, aut: Autorizacao) -> bool:
        detalhes = json.dumps(
            {"acao": aut.acao, "vaga": aut.vaga, "pacote": aut.pacote}, separators=(",", ":")
        )
        linha = BilheteUsado(
            nonce=aut.nonce,
            emitido_em=aut.emitida_em,
            expira_em=aut.expira_em,
            usado_em=datetime.now(UTC),
            detalhes=self._cofre.cifrar(detalhes),
        )
        try:
            with self._sessoes.begin() as sessao:
                sessao.add(linha)
        except IntegrityError:
            return False  # o nonce já existia: bilhete usado antes
        return True

    def registrar_resultado(self, nonce: str, resultado: str) -> None:
        """Depois do envio: 'enviado' ou 'falhou'. Só grava uma vez."""
        if resultado not in RESULTADOS:
            raise ValueError(f"Resultado deve ser um de {sorted(RESULTADOS)}.")
        with self._sessoes.begin() as sessao:
            linha = sessao.get(BilheteUsado, nonce)
            if linha is None:
                raise ValueError("Bilhete não encontrado no registro.")
            if linha.resultado is not None:
                raise ValueError("O resultado deste bilhete já foi registrado.")
            linha.resultado = resultado

    def auditoria(self) -> list[EntradaAuditoria]:
        """Bilhetes usados, do mais recente para o mais antigo, já decifrados."""
        with self._sessoes() as sessao:
            linhas = sessao.scalars(
                select(BilheteUsado).order_by(BilheteUsado.usado_em.desc())
            ).all()
        entradas = []
        for linha in linhas:
            dados = json.loads(self._cofre.decifrar(linha.detalhes))
            entradas.append(
                EntradaAuditoria(
                    acao=dados["acao"],
                    vaga=dados["vaga"],
                    pacote=dados["pacote"],
                    emitido_em=linha.emitido_em,
                    usado_em=linha.usado_em,
                    resultado=linha.resultado,
                )
            )
        return entradas
