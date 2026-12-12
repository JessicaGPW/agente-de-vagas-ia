"""Panorama semanal das vagas, sem dado pessoal, para outro projeto ler (ADR-0026).

O arquivo leva só contagens e nomes da lista fixa de competências: nada de texto de
vaga, título, empresa, link, CV, contato, datas ou status de candidatura. Antes de
gravar, o próprio arquivo é conferido contra o esquema; se algo fugir dele, nada é
gravado. A análise ATS (texto livre e cifrado) não é lida: as lacunas saem da mesma
lista fixa aplicada ao texto do perfil.
"""

import json
import re
from collections import Counter
from collections.abc import Iterable, Sequence
from datetime import date
from pathlib import Path
from typing import Any, Protocol

from agente_vagas.competencias import ListaCompetencias
from agente_vagas.config import RAIZ_PROJETO
from agente_vagas.filtros import Senioridade, senioridades_do_titulo
from agente_vagas.perfil.modelo import PerfilMestre
from agente_vagas.seguranca.arquivos import gravar_privado

VERSAO_ESQUEMA = 1
NOME_ARQUIVO = "panorama-vagas.json"
MINIMO_CANDIDATURAS = 3  # com menos, o bloco agregado poderia apontar uma vaga específica
MAXIMO_VAGAS_NOTA_ALTA = 10
_TAMANHO_MAXIMO = 64 * 1024  # bytes; um panorama de verdade fica bem abaixo disto
_PASTAS_PROIBIDAS = ("dados", "exports", "cvs")  # dado pessoal deste projeto

_NIVEIS = tuple(n.value for n in Senioridade)
_CHAVES = {
    "versao_esquema",
    "semana",
    "total_vagas",
    "senioridade",
    "competencias",
    "lacunas",
    "vagas_nota_alta",
    "nota_ats_media",
    "candidaturas_agregado",
}
_SEMANA = re.compile(r"\d{4}-W\d{2}")


class PanoramaInvalido(ValueError):
    """O panorama fugiu do esquema v1: não é gravado (nem lido do outro lado da ponte)."""


class VagaParaPanorama(Protocol):
    @property
    def titulo(self) -> str: ...
    @property
    def descricao(self) -> str: ...
    @property
    def nota_ats(self) -> int | None: ...


def semana_iso(dia: date) -> str:
    ano, semana, _ = dia.isocalendar()
    return f"{ano}-W{semana:02d}"


def competencias_do_perfil(perfil: PerfilMestre, lista: ListaCompetencias) -> frozenset[str]:
    """Competências da lista que aparecem em algum lugar do perfil (contatos ficam de fora)."""
    partes = [perfil.titulo, perfil.resumo, *perfil.habilidades, *perfil.cursos]
    partes += [f"{e.cargo} {e.descricao}" for e in perfil.experiencias]
    partes += [f"{p.titulo} {p.descricao}" for p in perfil.projetos]
    partes += [c.nome for c in perfil.certificacoes]
    partes += [f"{f.curso} {f.atividades}" for f in perfil.formacoes]
    if perfil.github:
        partes.append(perfil.github.readme_perfil)
        for r in perfil.github.repositorios:
            partes += [r.descricao, r.linguagem, *r.topicos]
    return lista.da_vaga("\n".join(partes))


def _niveis(titulo: str) -> list[str]:
    return sorted(n.value for n in senioridades_do_titulo(titulo))


def _contar_niveis(vagas: Sequence[VagaParaPanorama]) -> dict[str, int]:
    contagem = dict.fromkeys(_NIVEIS, 0)
    for v in vagas:
        for nivel in _niveis(v.titulo):
            contagem[nivel] += 1
    return contagem


def montar(
    vagas: Sequence[VagaParaPanorama],
    lista: ListaCompetencias,
    competencias_perfil: frozenset[str],
    vagas_candidaturas: Sequence[VagaParaPanorama],
    nota_alta: int,
    dia: date,
) -> dict[str, Any]:
    """Monta o panorama. `vagas` = ativas, aprovadas no filtro e não suspeitas."""
    por_vaga = [lista.da_vaga(f"{v.titulo}\n{v.descricao}") for v in vagas]
    frequencia: Counter[str] = Counter(c for achadas in por_vaga for c in achadas)
    lacunas = {c: n for c, n in frequencia.items() if c not in competencias_perfil}

    boas = sorted(
        ((v, achadas) for v, achadas in zip(vagas, por_vaga, strict=True) if v.nota_ats),
        key=lambda par: par[0].nota_ats or 0,
        reverse=True,
    )
    boas = [par for par in boas if (par[0].nota_ats or 0) >= nota_alta][:MAXIMO_VAGAS_NOTA_ALTA]
    notas = [v.nota_ats for v in vagas if v.nota_ats is not None]

    agregado: dict[str, Any] | None = None
    if len(vagas_candidaturas) >= MINIMO_CANDIDATURAS:
        cand: Counter[str] = Counter(
            c for v in vagas_candidaturas for c in lista.da_vaga(f"{v.titulo}\n{v.descricao}")
        )
        agregado = {
            "senioridade": _contar_niveis(vagas_candidaturas),
            "competencias": dict(sorted(cand.items())),
        }

    return {
        "versao_esquema": VERSAO_ESQUEMA,
        "semana": semana_iso(dia),
        "total_vagas": len(vagas),
        "senioridade": _contar_niveis(vagas),
        "competencias": dict(sorted(frequencia.items())),
        "lacunas": dict(sorted(lacunas.items())),
        "vagas_nota_alta": [
            {"id": f"v{i:02d}", "senioridade": _niveis(v.titulo), "competencias": sorted(achadas)}
            for i, (v, achadas) in enumerate(boas, start=1)
        ],
        "nota_ats_media": round(sum(notas) / len(notas), 1) if notas else None,
        "candidaturas_agregado": agregado,
    }


def _contagem(valor: object, campo: str, nomes: Iterable[str], minimo: int) -> None:
    if not isinstance(valor, dict):
        raise PanoramaInvalido(f"{campo}: esperado um objeto")
    permitidos = set(nomes)
    for chave, n in valor.items():
        if chave not in permitidos:
            raise PanoramaInvalido(f"{campo}: nome fora da lista ({chave!r})")
        if type(n) is not int or n < minimo:
            raise PanoramaInvalido(f"{campo}.{chave}: contagem inválida")


def _niveis_completos(valor: object, campo: str) -> None:
    _contagem(valor, campo, _NIVEIS, 0)
    if not isinstance(valor, dict) or set(valor) != set(_NIVEIS):
        raise PanoramaInvalido(f"{campo}: precisa ter os níveis {', '.join(_NIVEIS)}")


def validar(dados: object, nomes: frozenset[str]) -> None:
    """Confere o esquema v1 campo a campo. Qualquer desvio: PanoramaInvalido."""
    if not isinstance(dados, dict) or set(dados) != _CHAVES:
        raise PanoramaInvalido("campos diferentes do esquema v1")
    if dados["versao_esquema"] != VERSAO_ESQUEMA or type(dados["versao_esquema"]) is not int:
        raise PanoramaInvalido("versao_esquema diferente de 1")
    if not isinstance(dados["semana"], str) or not _SEMANA.fullmatch(dados["semana"]):
        raise PanoramaInvalido("semana fora do formato AAAA-Wnn")
    total = dados["total_vagas"]
    if type(total) is not int or total < 0:
        raise PanoramaInvalido("total_vagas inválido")
    _niveis_completos(dados["senioridade"], "senioridade")
    _contagem(dados["competencias"], "competencias", nomes, 1)
    _contagem(dados["lacunas"], "lacunas", nomes, 1)

    vagas = dados["vagas_nota_alta"]
    if not isinstance(vagas, list) or len(vagas) > MAXIMO_VAGAS_NOTA_ALTA:
        raise PanoramaInvalido(f"vagas_nota_alta: lista com até {MAXIMO_VAGAS_NOTA_ALTA}")
    for i, vaga in enumerate(vagas, start=1):
        if not isinstance(vaga, dict) or set(vaga) != {"id", "senioridade", "competencias"}:
            raise PanoramaInvalido("vagas_nota_alta: campos diferentes do esquema")
        if vaga["id"] != f"v{i:02d}":
            raise PanoramaInvalido("vagas_nota_alta: id fora da sequência v01, v02...")
        for campo, permitidos in (("senioridade", set(_NIVEIS)), ("competencias", nomes)):
            itens = vaga[campo]
            if not isinstance(itens, list) or not all(
                isinstance(x, str) and x in permitidos for x in itens
            ):
                raise PanoramaInvalido(f"vagas_nota_alta.{campo}: valor fora da lista")

    media = dados["nota_ats_media"]
    if media is not None and (type(media) not in (int, float) or not 0 <= media <= 100):
        raise PanoramaInvalido("nota_ats_media fora de 0 a 100")

    agregado = dados["candidaturas_agregado"]
    if agregado is not None:
        if not isinstance(agregado, dict) or set(agregado) != {"senioridade", "competencias"}:
            raise PanoramaInvalido("candidaturas_agregado: campos diferentes do esquema")
        _niveis_completos(agregado["senioridade"], "candidaturas_agregado.senioridade")
        _contagem(agregado["competencias"], "candidaturas_agregado.competencias", nomes, 1)

    if len(json.dumps(dados, ensure_ascii=False).encode()) > _TAMANHO_MAXIMO:
        raise PanoramaInvalido("arquivo grande demais para um panorama")


def gravar(dados: dict[str, Any], pasta: Path, nomes: frozenset[str]) -> Path:
    """Valida e grava só `panorama-vagas.json` na pasta indicada, que já precisa existir."""
    destino = pasta.resolve()
    for proibida in _PASTAS_PROIBIDAS:
        if destino.is_relative_to((RAIZ_PROJETO / proibida).resolve()):
            raise PanoramaInvalido(f"não grava dentro de {proibida}/ (dado pessoal)")
    if not destino.is_dir():
        raise PanoramaInvalido(f"a pasta {pasta} não existe")
    validar(dados, nomes)
    arquivo = destino / NOME_ARQUIVO
    texto = json.dumps(dados, ensure_ascii=False, indent=2) + "\n"
    gravar_privado(arquivo, texto.encode("utf-8"))
    return arquivo
