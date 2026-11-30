"""Formato padrão de uma vaga. Todo conector devolve vagas neste formato."""

import hashlib
from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, Field, HttpUrl


class Modalidade(StrEnum):
    REMOTO = "remoto"
    HIBRIDO = "hibrido"
    PRESENCIAL = "presencial"
    NAO_INFORMADO = "nao_informado"


class Vaga(BaseModel):
    fonte: str = Field(description="Nome do conector, ex.: 'radix'")
    id_externo: str = Field(description="Identificador da vaga no site de origem")
    titulo: str
    empresa: str
    local: str | None = None
    modalidade: Modalidade = Modalidade.NAO_INFORMADO
    descricao: str = ""
    url: HttpUrl
    coletada_em: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @property
    def chave_unica(self) -> str:
        """Identifica a vaga sem repetição, para não gastar tokens com vaga já vista."""
        bruto = f"{self.fonte}:{self.id_externo}".encode()
        return hashlib.sha256(bruto).hexdigest()
