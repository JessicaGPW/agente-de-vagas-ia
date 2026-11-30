"""Gravar e consultar vagas. Toda leitura/escrita de vagas passa por aqui."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from agente_vagas.banco.modelos import BilheteUsado, VagaRegistro
from agente_vagas.dominio.vaga import Vaga
from agente_vagas.seguranca.texto_externo import Suspeita


@dataclass(frozen=True)
class ResumoGravacao:
    novas: int
    atualizadas: int
    encerradas: int


class RepositorioVagas:
    def __init__(self, sessoes: sessionmaker[Session]) -> None:
        self._sessoes = sessoes

    def descricoes_conhecidas(self, fonte: str) -> dict[str, str]:
        """chave_unica -> descrição, das vagas já vistas desta fonte.

        Usado para não baixar de novo a descrição (economia) e ainda assim
        reaplicar os filtros, que dependem dela.
        """
        with self._sessoes() as s:
            linhas = s.execute(
                select(VagaRegistro.chave_unica, VagaRegistro.descricao).where(
                    VagaRegistro.fonte == fonte
                )
            )
            return {chave: descricao for chave, descricao in linhas}

    def registrar_coleta(
        self,
        fonte: str,
        vagas: Iterable[Vaga],
        motivos: dict[str, str | None],
        agora: datetime | None = None,
        suspeitas: dict[str, Suspeita] | None = None,
    ) -> ResumoGravacao:
        """Grava a coleta do dia.

        - vaga nova: insere;
        - vaga já vista: atualiza dados e `ultima_vez_em`;
        - vaga que sumiu do site: marca `ativa = False` (não apaga: vira histórico).
        `motivos[chave]` é None quando a vaga passou no filtro.
        `suspeitas[chave]`: sinais e trecho de vaga suspeita (reavaliados a cada coleta).
        """
        agora = agora or datetime.now(UTC)
        suspeitas = suspeitas or {}
        novas = atualizadas = 0
        vistas: set[str] = set()
        with self._sessoes.begin() as s:
            for vaga in vagas:
                chave = vaga.chave_unica
                vistas.add(chave)
                motivo = motivos.get(chave)
                suspeita = suspeitas.get(chave)
                sinais = "; ".join(suspeita.sinais)[:1000] if suspeita else None
                trecho = suspeita.trecho if suspeita else None
                registro = s.get(VagaRegistro, chave)
                if registro is None:
                    s.add(
                        VagaRegistro(
                            chave_unica=chave,
                            fonte=fonte,
                            id_externo=vaga.id_externo,
                            titulo=vaga.titulo,
                            empresa=vaga.empresa,
                            local=vaga.local,
                            modalidade=vaga.modalidade.value,
                            descricao=vaga.descricao,
                            url=str(vaga.url),
                            primeira_vez_em=agora,
                            ultima_vez_em=agora,
                            ativa=True,
                            passou_filtro=motivo is None,
                            motivo_descarte=motivo,
                            sinais_suspeitos=sinais,
                            trecho_suspeito=trecho,
                        )
                    )
                    novas += 1
                else:
                    registro.titulo = vaga.titulo
                    registro.local = vaga.local
                    registro.modalidade = vaga.modalidade.value
                    if vaga.descricao:
                        registro.descricao = vaga.descricao
                    registro.url = str(vaga.url)
                    registro.ultima_vez_em = agora
                    registro.ativa = True
                    registro.passou_filtro = motivo is None
                    registro.motivo_descarte = motivo
                    registro.sinais_suspeitos = sinais
                    registro.trecho_suspeito = trecho
                    atualizadas += 1

            consulta = (
                update(VagaRegistro)
                .where(VagaRegistro.fonte == fonte, VagaRegistro.ativa.is_(True))
                .values(ativa=False)
            )
            if vistas:
                consulta = consulta.where(VagaRegistro.chave_unica.not_in(vistas))
            encerradas = s.execute(consulta).rowcount or 0  # type: ignore[attr-defined]
        return ResumoGravacao(novas=novas, atualizadas=atualizadas, encerradas=encerradas)

    def aprovadas_ativas(self) -> list[VagaRegistro]:
        with self._sessoes() as s:
            return list(
                s.scalars(
                    select(VagaRegistro)
                    .where(VagaRegistro.ativa.is_(True), VagaRegistro.passou_filtro.is_(True))
                    .order_by(
                        VagaRegistro.nota_ats.desc().nulls_last(),
                        VagaRegistro.primeira_vez_em.desc(),
                    )
                )
            )

    def pendentes_de_analise(self, versao_perfil: str, limite: int) -> list[VagaRegistro]:
        """Vagas ativas que passaram no filtro e ainda não foram analisadas com este perfil.

        Regra 5: vaga já analisada não volta para a IA, a não ser que o perfil mude.
        """
        with self._sessoes() as s:
            return list(
                s.scalars(
                    select(VagaRegistro)
                    .where(
                        VagaRegistro.ativa.is_(True),
                        VagaRegistro.passou_filtro.is_(True),
                        VagaRegistro.sinais_suspeitos.is_(None),  # suspeita não vai à IA
                        or_(
                            VagaRegistro.versao_perfil.is_(None),
                            VagaRegistro.versao_perfil != versao_perfil,
                        ),
                    )
                    .order_by(VagaRegistro.primeira_vez_em.desc())
                    .limit(limite)
                )
            )

    def gravar_analise(
        self, chave_unica: str, nota: int, analise_cifrada: str, versao_perfil: str
    ) -> None:
        with self._sessoes.begin() as s:
            registro = s.get(VagaRegistro, chave_unica)
            if registro is None:
                raise KeyError(chave_unica)
            registro.nota_ats = nota
            registro.analise_ats = analise_cifrada
            registro.versao_perfil = versao_perfil
            registro.analisado_em = datetime.now(UTC)

    def buscar_por_codigo(self, codigo: str) -> list[VagaRegistro]:
        """Vagas cujo identificador no site começa com `codigo` (o mostrado em `vagas`)."""
        with self._sessoes() as s:
            consulta = select(VagaRegistro).where(
                VagaRegistro.id_externo.startswith(codigo, autoescape=True)
            )
            return list(s.scalars(consulta.limit(2)))

    def suspeitas(self) -> list[VagaRegistro]:
        """Histórico de bloqueios: toda vaga marcada como suspeita, ainda no site ou não."""
        with self._sessoes() as s:
            return list(
                s.scalars(
                    select(VagaRegistro)
                    .where(VagaRegistro.sinais_suspeitos.is_not(None))
                    .order_by(VagaRegistro.primeira_vez_em.desc())
                )
            )

    def ultima_coleta(self, fonte: str) -> datetime | None:
        """Quando a fonte foi coletada pela última vez (para no máximo uma coleta por dia)."""
        with self._sessoes() as s:
            ultima = s.scalar(
                select(func.max(VagaRegistro.ultima_vez_em)).where(VagaRegistro.fonte == fonte)
            )
        if ultima is not None and ultima.tzinfo is None:
            ultima = ultima.replace(tzinfo=UTC)  # SQLite devolve sem fuso; gravamos em UTC
        return ultima

    def para_alertar(self, nota_alerta: int) -> list[VagaRegistro]:
        """Vagas ativas, boas e seguras que ainda não foram avisadas no Telegram."""
        with self._sessoes() as s:
            return list(
                s.scalars(
                    select(VagaRegistro)
                    .where(
                        VagaRegistro.ativa.is_(True),
                        VagaRegistro.passou_filtro.is_(True),
                        VagaRegistro.sinais_suspeitos.is_(None),
                        VagaRegistro.nota_ats >= nota_alerta,
                        VagaRegistro.alertado_em.is_(None),
                    )
                    .order_by(VagaRegistro.nota_ats.desc())
                )
            )

    def marcar_alertada(self, chave_unica: str) -> None:
        with self._sessoes.begin() as s:
            s.execute(
                update(VagaRegistro)
                .where(VagaRegistro.chave_unica == chave_unica)
                .values(alertado_em=datetime.now(UTC))
            )

    def vistas_desde(self, desde: datetime) -> list[VagaRegistro]:
        """Vagas que apareceram ou foram analisadas a partir de `desde` (resumo do dia)."""
        with self._sessoes() as s:
            return list(
                s.scalars(
                    select(VagaRegistro).where(
                        or_(
                            VagaRegistro.primeira_vez_em >= desde,
                            VagaRegistro.analisado_em >= desde,
                        )
                    )
                )
            )


class RegistroDeBilhetesNoBanco:
    """Uso único dos bilhetes de aprovação, gravado no banco (ADR-0021).

    Atômico: é só um INSERT na chave primária. Se dois programas tentarem usar o
    mesmo bilhete ao mesmo tempo, o banco aceita um e recusa o outro.
    """

    def __init__(self, sessoes: sessionmaker[Session]) -> None:
        self._sessoes = sessoes

    def consumir(self, nonce: str, expira_em: datetime) -> bool:
        try:
            with self._sessoes.begin() as sessao:
                sessao.add(
                    BilheteUsado(nonce=nonce, usado_em=datetime.now(UTC), expira_em=expira_em)
                )
        except IntegrityError:
            return False
        return True
