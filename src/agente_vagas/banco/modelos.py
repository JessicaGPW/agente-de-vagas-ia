"""Tabelas do banco. Mudou algo aqui? Crie uma migração (ver docs/banco.md)."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class VagaRegistro(Base):
    """Uma vaga vista pelo Coletor.

    A análise ATS fala da carreira da pessoa usuária, por isso fica cifrada (`analise_ats`).
    Só a nota fica aberta, para ordenar as vagas.
    """

    __tablename__ = "vagas"

    chave_unica: Mapped[str] = mapped_column(String(64), primary_key=True)
    fonte: Mapped[str] = mapped_column(String(50), index=True)
    id_externo: Mapped[str] = mapped_column(String(200))
    titulo: Mapped[str] = mapped_column(String(300))
    empresa: Mapped[str] = mapped_column(String(200))
    local: Mapped[str | None] = mapped_column(String(200))
    modalidade: Mapped[str] = mapped_column(String(20))
    descricao: Mapped[str] = mapped_column(Text, default="")
    url: Mapped[str] = mapped_column(String(500))

    primeira_vez_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ultima_vez_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    ativa: Mapped[bool] = mapped_column(Boolean, default=True, index=True)

    passou_filtro: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    motivo_descarte: Mapped[str | None] = mapped_column(String(200))

    nota_ats: Mapped[int | None] = mapped_column(Integer, index=True)
    analise_ats: Mapped[str | None] = mapped_column(Text)
    versao_perfil: Mapped[str | None] = mapped_column(String(32))
    analisado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Vaga com texto que tenta manipular a IA ou com link perigoso (ADR-0018): fica fora
    # da lista, da análise e do CV, mas guardada para o histórico de bloqueios.
    sinais_suspeitos: Mapped[str | None] = mapped_column(String(1000))
    trecho_suspeito: Mapped[str | None] = mapped_column(Text)

    # Quando o Telegram avisou desta vaga (ADR-0020): cada vaga é alertada uma vez só.
    alertado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class BilheteUsado(Base):
    """Bilhete de autorização já usado: uso único + trilha de auditoria (ADR-0021).

    `nonce` é a chave primária: o INSERT falha se o bilhete já foi usado, mesmo com
    dois processos ao mesmo tempo. Ação, vaga e impressão do pacote dizem o que a pessoa usuária
    aprovou; como formam o histórico de candidaturas (dado pessoal, regra 2), ficam
    cifrados em `detalhes`. Datas e resultado ficam abertos para conferência.
    """

    __tablename__ = "bilhetes_usados"

    nonce: Mapped[str] = mapped_column(String(64), primary_key=True)
    emitido_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expira_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    usado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    resultado: Mapped[str | None] = mapped_column(String(20))
    detalhes: Mapped[str] = mapped_column(Text)
