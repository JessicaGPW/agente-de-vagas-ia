"""Competências de uma vaga, tiradas de uma lista fixa (ADR-0026).

Busca por texto, sem IA: custo zero e resultado previsível. A saída só contém nomes
da lista, nunca trechos da vaga. É isso que deixa o panorama semanal sem texto livre
(sem dado pessoal e sem instrução escondida).
"""

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

from agente_vagas.config import RAIZ_PROJETO
from agente_vagas.filtros import normalizar

ARQUIVO_COMPETENCIAS = RAIZ_PROJETO / "config" / "competencias.toml"

# Nome: letras (com acento), números, espaço e . + # / -; até 40 caracteres, sem quebra de linha.
_NOME_VALIDO = re.compile(r"[^\W_][\w .+#/-]{0,39}")
_MAX_VARIANTES = 10


class ListaInvalida(ValueError):
    """config/competencias.toml fora do formato esperado."""


@dataclass(frozen=True)
class ListaCompetencias:
    padroes: tuple[tuple[str, re.Pattern[str]], ...]

    @property
    def nomes(self) -> frozenset[str]:
        return frozenset(nome for nome, _ in self.padroes)

    def da_vaga(self, texto: str) -> frozenset[str]:
        """Nomes da lista citados no texto. Nunca devolve nada que não esteja na lista."""
        normal = normalizar(texto)
        return frozenset(nome for nome, padrao in self.padroes if padrao.search(normal))


def _padrao(jeitos: list[str]) -> re.Pattern[str]:
    # Palavra inteira: antes e depois não pode haver letra ou número.
    # O mais longo vem primeiro para "apache spark" ganhar de "spark".
    alternativas = "|".join(re.escape(j) for j in sorted(jeitos, key=len, reverse=True))
    return re.compile(rf"(?<![a-z0-9])(?:{alternativas})(?![a-z0-9])")


def carregar(arquivo: Path = ARQUIVO_COMPETENCIAS) -> ListaCompetencias:
    """Lê e valida a lista. Qualquer erro de formato para tudo (ListaInvalida)."""
    with arquivo.open("rb") as f:
        dados = tomllib.load(f)
    tabela = dados.get("competencias")
    if not isinstance(tabela, dict) or not tabela:
        raise ListaInvalida("falta a tabela [competencias] ou ela está vazia")

    dono: dict[str, str] = {}  # jeito de escrever normalizado -> nome
    padroes: list[tuple[str, re.Pattern[str]]] = []
    for nome, variantes in tabela.items():
        if not _NOME_VALIDO.fullmatch(nome):
            raise ListaInvalida(f"nome inválido: {nome!r}")
        if not isinstance(variantes, list) or len(variantes) > _MAX_VARIANTES:
            raise ListaInvalida(f"{nome}: use uma lista com até {_MAX_VARIANTES} variantes")
        jeitos: list[str] = []
        for bruto in [nome, *variantes]:
            if not isinstance(bruto, str) or not _NOME_VALIDO.fullmatch(bruto):
                raise ListaInvalida(f"{nome}: variante inválida {bruto!r}")
            jeito = normalizar(bruto)
            if jeito in dono and dono[jeito] != nome:
                raise ListaInvalida(f"'{bruto}' aparece em {dono[jeito]} e em {nome}")
            if jeito not in jeitos:
                dono[jeito] = nome
                jeitos.append(jeito)
        padroes.append((nome, _padrao(jeitos)))
    return ListaCompetencias(tuple(padroes))
