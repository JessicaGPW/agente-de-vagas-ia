"""Histórico de candidaturas: código da vaga e data de aplicação (ADR-0018).

Histórico de candidaturas é dado pessoal (regra 2): fica cifrado em
`dados/candidaturas.enc`, legível só com a CHAVE_CRIPTOGRAFIA do .env. Hoje a pessoa usuária
registra à mão as que enviou; na Etapa 7, o Candidator registra sozinho depois de cada
envio autorizado.
"""

from datetime import date
from pathlib import Path

from pydantic import BaseModel, Field, TypeAdapter

from agente_vagas.seguranca.arquivos import gravar_privado
from agente_vagas.seguranca.cripto import Cofre


class Candidatura(BaseModel):
    codigo: str  # código curto da vaga, o mesmo do comando `vagas`
    chave_unica: str
    titulo: str
    empresa: str
    fonte: str
    url: str
    aplicada_em: date
    indicacao: bool = False  # marcou no formulário que foi indicada por alguém da empresa
    observacao: str = Field(default="", max_length=300)


_LISTA = TypeAdapter(list[Candidatura])


class ErroCandidatura(Exception):
    """Pedido de registro inválido (ex.: a mesma vaga duas vezes)."""


class HistoricoCandidaturas:
    def __init__(self, arquivo: Path, cofre: Cofre) -> None:
        self._arquivo = arquivo
        self._cofre = cofre

    def listar(self) -> list[Candidatura]:
        if not self._arquivo.exists():
            return []
        texto = self._cofre.decifrar(self._arquivo.read_text(encoding="ascii"))
        return sorted(_LISTA.validate_json(texto), key=lambda c: c.aplicada_em, reverse=True)

    def registrar(self, candidatura: Candidatura) -> None:
        if candidatura.aplicada_em > date.today():
            raise ErroCandidatura("A data de aplicação não pode estar no futuro.")
        atuais = self.listar()
        if any(c.chave_unica == candidatura.chave_unica for c in atuais):
            raise ErroCandidatura(f"A vaga {candidatura.codigo} já está no histórico.")
        dados = _LISTA.dump_json([*atuais, candidatura]).decode()
        gravar_privado(self._arquivo, self._cofre.cifrar(dados).encode("ascii"))
