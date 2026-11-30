"""Sugestões de novos filtros, sempre aprovadas pela pessoa usuária antes de valer.

Fluxo:
    agente observa as vagas -> cria SUGESTÃO (pendente) -> a pessoa usuária aprova ou recusa
    -> só as APROVADAS entram no filtro. Recusadas não voltam a ser sugeridas.

Hoje as sugestões vêm de regras simples (`sugerir_por_cargo`). Na Etapa 4 o
Analista ATS passa a sugerir também, usando a mesma estrutura (origem="ia").
Os dados ficam em dados/refinamentos.json: local e fora do Git, porque
revelam preferências pessoais. Ver ADR-0007.
"""

import json
import re
import unicodedata
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, Field

from agente_vagas.dominio.vaga import Vaga


class Status(StrEnum):
    PENDENTE = "pendente"
    APROVADA = "aprovada"
    RECUSADA = "recusada"


class TipoFiltro(StrEnum):
    EXCLUIR_TERMO_TITULO = "excluir_termo_titulo"


class Sugestao(BaseModel):
    id: int
    tipo: TipoFiltro
    valor: str
    motivo: str
    exemplos: list[str] = Field(default_factory=list)
    origem: str = "regras"
    status: Status = Status.PENDENTE
    criada_em: datetime = Field(default_factory=lambda: datetime.now(UTC))
    decidida_em: datetime | None = None


class Registro(BaseModel):
    sugestoes: list[Sugestao] = Field(default_factory=list)


def _normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return sem_acento.lower()


class Refinamentos:
    def __init__(self, arquivo: Path) -> None:
        self.arquivo = arquivo
        self.registro = (
            Registro.model_validate_json(arquivo.read_text("utf-8"))
            if arquivo.exists()
            else Registro()
        )

    def salvar(self) -> None:
        self.arquivo.parent.mkdir(parents=True, exist_ok=True)
        dados = self.registro.model_dump(mode="json")
        self.arquivo.write_text(json.dumps(dados, ensure_ascii=False, indent=2), "utf-8")

    def _existe(self, tipo: TipoFiltro, valor: str) -> bool:
        return any(s.tipo == tipo and s.valor == valor for s in self.registro.sugestoes)

    def propor(
        self, tipo: TipoFiltro, valor: str, motivo: str, exemplos: list[str], origem: str
    ) -> Sugestao | None:
        """Registra uma sugestão nova. Ignora se já foi sugerida (inclusive recusada)."""
        valor = _normalizar(valor).strip()
        if not valor or self._existe(tipo, valor):
            return None
        novo_id = max((s.id for s in self.registro.sugestoes), default=0) + 1
        sugestao = Sugestao(
            id=novo_id, tipo=tipo, valor=valor, motivo=motivo, exemplos=exemplos[:3], origem=origem
        )
        self.registro.sugestoes.append(sugestao)
        return sugestao

    def decidir(self, id_sugestao: int, aprovar: bool) -> Sugestao:
        """Só por ação explícita da pessoa usuária (`refinamentos aprovar/recusar`)."""
        for s in self.registro.sugestoes:
            if s.id == id_sugestao:
                if s.status is not Status.PENDENTE:
                    raise ValueError(f"Sugestão {id_sugestao} já foi {s.status.value}.")
                s.status = Status.APROVADA if aprovar else Status.RECUSADA
                s.decidida_em = datetime.now(UTC)
                return s
        raise KeyError(f"Sugestão {id_sugestao} não existe.")

    def pendentes(self) -> list[Sugestao]:
        return [s for s in self.registro.sugestoes if s.status is Status.PENDENTE]

    def termos_aprovados(self) -> tuple[str, ...]:
        return tuple(
            s.valor
            for s in self.registro.sugestoes
            if s.status is Status.APROVADA and s.tipo is TipoFiltro.EXCLUIR_TERMO_TITULO
        )


# Famílias de cargo que costumam pedir mais experiência que pleno, mesmo sem "sênior" no título.
_CARGOS: tuple[tuple[str, str, str], ...] = (
    (r"\blider|\blideranca", "lider", "cargos de liderança costumam exigir experiência sênior"),
    (r"\btech lead\b", "tech lead", "tech lead costuma exigir experiência sênior"),
    (r"\bcoordena", "coordena", "coordenação costuma ser cargo de gestão"),
    (r"\bgerente\b", "gerente", "gerência costuma ser cargo de gestão"),
    (r"\barquitet", "arquitet", "arquitetura costuma exigir experiência sênior"),
    (r"\bespecialista\b", "especialista", "especialista costuma ser acima de pleno"),
    (r"\bsme\b", "sme", "SME (especialista no assunto) costuma ser acima de pleno"),
)


def sugerir_por_cargo(vagas_aprovadas: list[Vaga], refinamentos: Refinamentos) -> list[Sugestao]:
    """Olha as vagas que passaram no filtro e sugere excluir famílias de cargo acima de pleno."""
    novas: list[Sugestao] = []
    for padrao, termo, motivo in _CARGOS:
        exemplos = [v.titulo for v in vagas_aprovadas if re.search(padrao, _normalizar(v.titulo))]
        if not exemplos:
            continue
        sugestao = refinamentos.propor(
            TipoFiltro.EXCLUIR_TERMO_TITULO,
            termo,
            f"{motivo} ({len(exemplos)} vaga(s) hoje)",
            exemplos,
            origem="regras",
        )
        if sugestao:
            novas.append(sugestao)
    return novas
