"""Filtro de critérios fixos (regras sem IA, custo zero de tokens).

Roda antes do Analista ATS: só vagas aprovadas aqui gastam tokens.
Ver ADR-0006.
"""

import re
import tomllib
import unicodedata
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

from agente_vagas.dominio.vaga import Modalidade, Vaga


class Graduacao(StrEnum):
    EXIGE = "exige"  # graduação completa ou em curso
    NAO_EXIGE = "nao_exige"  # deixa claro que não precisa
    INDEFINIDO = "indefinido"  # a descrição não fala; o Analista ATS avalia depois


def _normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return sem_acento.lower()


_EXIGE = re.compile(
    r"superior completo|ensino superior|formacao superior|nivel superior|graduacao em"
    r"|graduad[oa] em|bacharel|tecnologo|cursando|formad[oa] em|pos-graduacao|mestrado"
)
_NAO_EXIGE = re.compile(
    r"ensino medio|jovem aprendiz|nao (?:e )?(?:necessari[oa]|exigid[oa]) (?:ter )?"
    r"(?:formacao|graduacao|diploma)|sem exigencia de formacao"
)


class Senioridade(StrEnum):
    JUNIOR = "junior"
    PLENO = "pleno"
    SENIOR = "senior"
    NAO_INFORMADO = "nao_informado"


_NIVEIS: tuple[tuple[Senioridade, re.Pattern[str]], ...] = (
    (Senioridade.JUNIOR, re.compile(r"\b(?:junior|jr)\b")),
    (Senioridade.PLENO, re.compile(r"\b(?:pleno|pl)\b")),
    (Senioridade.SENIOR, re.compile(r"\b(?:senior|sr)\b")),
)


def senioridades_do_titulo(titulo: str) -> frozenset[Senioridade]:
    """Níveis citados no título. "Pleno/Sênior" devolve {PLENO, SENIOR}."""
    texto = _normalizar(titulo)
    niveis = frozenset(nivel for nivel, padrao in _NIVEIS if padrao.search(texto))
    return niveis or frozenset({Senioridade.NAO_INFORMADO})


_SALARIO = re.compile(r"R\$\s?(\d{1,3}(?:\.\d{3})+|\d+)(?:,\d{2})?")


def classificar_graduacao(descricao: str) -> Graduacao:
    texto = _normalizar(descricao)
    if _EXIGE.search(texto):
        return Graduacao.EXIGE
    if _NAO_EXIGE.search(texto):
        return Graduacao.NAO_EXIGE
    return Graduacao.INDEFINIDO


def maior_salario_informado(descricao: str) -> int | None:
    """Maior valor em R$ citado na descrição, ou None se a vaga não informa salário."""
    valores = [int(m.group(1).replace(".", "")) for m in _SALARIO.finditer(descricao)]
    return max(valores) if valores else None


@dataclass(frozen=True)
class Criterios:
    """Preferências da pessoa usuária. Critério que ela não preencheu não filtra (ADR-0025)."""

    modalidades_aceitas: frozenset[Modalidade] = frozenset(Modalidade)
    termos_excluidos_titulo: tuple[str, ...] = ()
    senioridades_aceitas: frozenset[Senioridade] = frozenset(Senioridade)
    exigir_graduacao: bool = False
    pretensao_minima: int | None = None

    @property
    def aceita_senior(self) -> bool:
        return Senioridade.SENIOR in self.senioridades_aceitas

    @classmethod
    def de_dados(
        cls,
        dados: dict[str, object],
        pretensao_minima: int | None = None,
        termos_aprovados: tuple[str, ...] = (),
    ) -> "Criterios":
        """Monta os critérios a partir do conteúdo do TOML. Chave ausente = sem esse filtro."""
        termos = [*_lista(dados, "termos_excluidos_titulo"), *termos_aprovados]
        modalidades = _lista(dados, "modalidades_aceitas") or list(Modalidade)
        senioridades = _lista(dados, "senioridades_aceitas") or list(Senioridade)
        return cls(
            modalidades_aceitas=frozenset(Modalidade(m) for m in modalidades),
            termos_excluidos_titulo=tuple(dict.fromkeys(_normalizar(t) for t in termos)),
            senioridades_aceitas=frozenset(Senioridade(n) for n in senioridades),
            exigir_graduacao=bool(dados.get("exigir_graduacao", False)),
            pretensao_minima=pretensao_minima,
        )

    @classmethod
    def carregar(
        cls,
        arquivo: Path,
        pretensao_minima: int | None,
        termos_aprovados: tuple[str, ...] = (),
    ) -> "Criterios":
        """Lê config/criterios.toml (se existir) e soma os refinamentos aprovados."""
        dados: dict[str, object] = {}
        if arquivo.exists():
            with arquivo.open("rb") as f:
                dados = tomllib.load(f)
        return cls.de_dados(dados, pretensao_minima, termos_aprovados)


def _lista(dados: dict[str, object], chave: str) -> list[str]:
    valor = dados.get(chave, [])
    if not isinstance(valor, list):
        raise ValueError(f"'{chave}' em config/criterios.toml precisa ser uma lista.")
    return [str(v) for v in valor]


@dataclass
class Resultado:
    aprovadas: list[Vaga] = field(default_factory=list)
    descartadas: list[tuple[Vaga, str]] = field(default_factory=list)


def motivo_descarte(vaga: Vaga, criterios: Criterios) -> str | None:
    """Devolve o motivo em português simples, ou None se a vaga passa."""
    titulo = _normalizar(vaga.titulo)
    for termo in criterios.termos_excluidos_titulo:
        if termo in titulo:
            return f"título contém '{termo}'"
    niveis = senioridades_do_titulo(vaga.titulo)
    if not niveis & criterios.senioridades_aceitas:
        return "senioridade " + "/".join(sorted(n.value for n in niveis))
    if vaga.modalidade not in criterios.modalidades_aceitas:
        return f"modalidade {vaga.modalidade.value}"
    if criterios.exigir_graduacao and classificar_graduacao(vaga.descricao) is Graduacao.NAO_EXIGE:
        return "não exige graduação"
    if criterios.pretensao_minima is not None:
        salario = maior_salario_informado(vaga.descricao)
        # Salário não informado NÃO descarta: a maioria das vagas não mostra.
        if salario is not None and salario < criterios.pretensao_minima:
            return "salário informado abaixo da pretensão"
    return None


def filtrar(vagas: list[Vaga], criterios: Criterios) -> Resultado:
    resultado = Resultado()
    for vaga in vagas:
        motivo = motivo_descarte(vaga, criterios)
        if motivo is None:
            resultado.aprovadas.append(vaga)
        else:
            resultado.descartadas.append((vaga, motivo))
    return resultado
