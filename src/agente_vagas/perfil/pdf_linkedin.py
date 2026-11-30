"""Leitura do PDF do perfil do LinkedIn ("Mais > Salvar em PDF"), ADR-0013.

O PDF é um plano B ao export: traz experiências, formação, competências, idiomas e
certificações, mas em texto corrido. As regras abaixo reconhecem as seções pelos
títulos (em português ou inglês) e as experiências pelas linhas de data
("janeiro de 2022 - Present (2 anos)"). Como é uma leitura por padrões, a pessoa usuária
confere o resultado com `perfil ver` (regra 4: nada inventado).

Segurança: limite de tamanho e de páginas, PDF com senha é recusado, e todo texto
passa por `limpar`. O arquivo é lido no próprio computador, sem internet.
"""

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from agente_vagas.perfil.linkedin import DadosLinkedIn, ErroExport
from agente_vagas.perfil.modelo import Certificacao, Experiencia, Formacao, Idioma
from agente_vagas.seguranca.texto_externo import limpar

LIMITE_PDF_BYTES = 10 * 1024 * 1024
LIMITE_PAGINAS = 30
LIMITE_TEXTO = 300_000


def _normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", sem_acento).strip().lower()


_TITULOS = {
    "contato": "contato",
    "contact": "contato",
    "principais competencias": "competencias",
    "top skills": "competencias",
    "idiomas": "idiomas",
    "languages": "idiomas",
    "certificacoes": "certificacoes",
    "certifications": "certificacoes",
    "honors-awards": "premios",
    "honors & awards": "premios",
    "premios": "premios",
    "premios e reconhecimentos": "premios",
    "publicacoes": "publicacoes",
    "publications": "publicacoes",
    "patentes": "outros",
    "patents": "outros",
    "resumo": "resumo",
    "summary": "resumo",
    "sobre": "resumo",
    "experiencia": "experiencia",
    "experience": "experiencia",
    "formacao academica": "formacao",
    "education": "formacao",
    "experiencia voluntaria": "outros",
    "volunteer experience": "outros",
}
_LATERAIS = {"contato", "competencias", "idiomas", "certificacoes", "premios", "publicacoes"}

_RODAPE = re.compile(r"^(?:page|pagina)\s+\d+\s+(?:of|de)\s+\d+$", re.IGNORECASE)
_MES_ANO = r"(?:[^\W\d_][\w.]*\s+(?:de\s+)?)?\d{4}"
_ATUAL = r"present|presente|o momento|momento|atual|now"
_DATA = re.compile(
    rf"^(?P<inicio>{_MES_ANO})\s*[-–]\s*(?P<fim>{_MES_ANO}|{_ATUAL})\s*(?:\(.*\))?$",
    re.IGNORECASE,
)
_DURACAO = re.compile(
    r"^(?:(?:\d+\s+(?:anos?|years?|m[eê]s(?:es)?|months?)\s*)+|menos de um ano|less than a year)$",
    re.IGNORECASE,
)
_GRAU_DATAS = re.compile(r"\((?P<inicio>[^()]*?)\s*[-–]\s*(?P<fim>[^()]*?)\)\s*$")
_IDIOMA = re.compile(r"^(?P<nome>.+?)\s*\((?P<nivel>[^()]*)\)$")
_MARCADORES = ("•", "-", "–", "·", "*", "▪", "◦")


def texto_do_pdf(
    arquivo: Path, *, limite_bytes: int = LIMITE_PDF_BYTES, limite_paginas: int = LIMITE_PAGINAS
) -> str:
    if arquivo.stat().st_size > limite_bytes:
        raise ErroExport(f"{arquivo.name} é grande demais para um PDF de perfil.")
    try:
        leitor = PdfReader(arquivo)
        if leitor.is_encrypted:
            raise ErroExport("O PDF está protegido por senha. Salve de novo pelo LinkedIn.")
        if len(leitor.pages) > limite_paginas:
            raise ErroExport(f"{arquivo.name} tem mais de {limite_paginas} páginas.")
        texto = "\n".join(pagina.extract_text() or "" for pagina in leitor.pages)
    except PdfReadError as erro:
        raise ErroExport(f"{arquivo.name} não é um PDF válido.") from erro
    return limpar(texto, LIMITE_TEXTO)


def _secoes(texto: str, nome: str) -> dict[str, list[str]]:
    secoes: dict[str, list[str]] = {}
    atual: str | None = None
    nome_normal = _normalizar(nome) if nome else ""
    for bruta in texto.splitlines():
        linha = bruta.strip()
        if not linha or _RODAPE.match(linha):
            continue
        titulo = _TITULOS.get(_normalizar(linha))
        if titulo:
            atual = titulo
            secoes.setdefault(atual, [])
            continue
        # A coluna lateral termina onde começa o seu nome (topo da coluna principal).
        if atual in _LATERAIS and nome_normal and _normalizar(linha) == nome_normal:
            atual = None
            continue
        if atual:
            secoes[atual].append(linha)
    return secoes


def _juntar(linhas: list[str]) -> str:
    """Junta linhas quebradas pelo PDF; marcadores de lista começam linha nova."""
    partes: list[str] = []
    for linha in linhas:
        if partes and not linha.startswith(_MARCADORES):
            partes[-1] += " " + linha
        else:
            partes.append(linha)
    return "\n".join(partes)


def _fim(texto: str) -> str:
    return "" if re.fullmatch(_ATUAL, texto.strip(), re.IGNORECASE) else texto.strip()


def _parece_descricao(linha: str) -> bool:
    return (
        len(linha) > 70
        or linha.endswith((".", ";", ":", "!", "?"))
        or linha.startswith(_MARCADORES)
    )


def _parece_local(linha: str) -> bool:
    chaves = ("brasil", "brazil", "remoto", "remote", "hibrido", "hybrid", "area", "region")
    return (
        len(linha) <= 70
        and not linha.endswith(".")
        and ("," in linha or any(c in _normalizar(linha) for c in chaves))
    )


@dataclass
class _Cabecalho:
    inicio: int  # primeira linha do cabeçalho (empresa ou cargo)
    data: int  # linha com as datas
    empresa: str
    cargo: str
    data_inicio: str
    data_fim: str


def _experiencias(linhas: list[str]) -> list[Experiencia]:
    achados = [(i, m) for i, linha in enumerate(linhas) if (m := _DATA.match(linha))]
    datas = [i for i, _ in achados]
    cabecalhos: list[_Cabecalho] = []
    grupo = ""  # empresa com vários cargos (vem seguida da duração total)
    for k, (i, m) in enumerate(achados):
        if i == 0:
            continue
        anterior = datas[k - 1] if k else -1
        cargo, candidato = linhas[i - 1], i - 2
        ultima = cabecalhos[-1].empresa if cabecalhos else ""
        if candidato <= anterior:
            empresa, inicio = grupo or ultima, i - 1
        elif _DURACAO.match(linhas[candidato]) and candidato - 1 > anterior:
            grupo = empresa = linhas[candidato - 1]
            inicio = candidato - 1
        elif grupo and (candidato == anterior + 1 or _parece_descricao(linhas[candidato])):
            empresa, inicio = grupo, i - 1
        else:
            grupo, empresa, inicio = "", linhas[candidato], candidato
        cabecalhos.append(_Cabecalho(inicio, i, empresa, cargo, m["inicio"], _fim(m["fim"])))

    experiencias: list[Experiencia] = []
    for k, c in enumerate(cabecalhos):
        fim_corpo = cabecalhos[k + 1].inicio if k + 1 < len(cabecalhos) else len(linhas)
        corpo = linhas[c.data + 1 : fim_corpo]
        local = corpo.pop(0) if corpo and _parece_local(corpo[0]) else ""
        experiencias.append(
            Experiencia(
                empresa=c.empresa,
                cargo=c.cargo,
                descricao=_juntar(corpo),
                local=local,
                inicio=c.data_inicio,
                fim=c.data_fim,
            )
        )
    return experiencias


def _eh_grau(linha: str) -> bool:
    return "·" in linha or bool(_GRAU_DATAS.search(linha))


def _formacoes(linhas: list[str]) -> list[Formacao]:
    # Junta a linha do curso que o PDF quebrou antes de fechar o parêntese das datas.
    unidas: list[str] = []
    for linha in linhas:
        if unidas and "(" in unidas[-1] and ")" not in unidas[-1]:
            unidas[-1] += " " + linha
        else:
            unidas.append(linha)

    formacoes: list[Formacao] = []
    i = 0
    while i < len(unidas):
        escola, curso, inicio, fim = unidas[i], "", "", ""
        if i + 1 < len(unidas) and _eh_grau(unidas[i + 1]):
            grau = unidas[i + 1]
            datas = _GRAU_DATAS.search(grau)
            if datas:
                inicio, fim = datas["inicio"].strip(), _fim(datas["fim"])
                grau = grau[: datas.start()]
            curso = grau.replace("·", " ").strip(" ,")
            i += 2
        else:
            i += 1
        formacoes.append(Formacao(instituicao=escola, curso=curso, inicio=inicio, fim=fim))
    return formacoes


def _idioma(linha: str) -> Idioma:
    m = _IDIOMA.match(linha)
    return Idioma(nome=m["nome"], nivel=m["nivel"]) if m else Idioma(nome=linha)


def interpretar_texto(texto: str, nome: str = "") -> DadosLinkedIn:
    """Transforma o texto do PDF nos campos do perfil. `nome` ajuda a achar o fim da lateral."""
    secoes = _secoes(texto, nome)
    dados = DadosLinkedIn()
    dados.resumo = _juntar(secoes.get("resumo", []))
    dados.habilidades = secoes.get("competencias", [])
    dados.idiomas = [_idioma(linha) for linha in secoes.get("idiomas", [])]
    dados.certificacoes = [Certificacao(nome=linha) for linha in secoes.get("certificacoes", [])]
    dados.experiencias = _experiencias(secoes.get("experiencia", []))
    dados.formacoes = _formacoes(secoes.get("formacao", []))
    return dados


def diagnosticar_pdf(arquivo: Path) -> dict[str, tuple[int, int]]:
    """Seções achadas no PDF: (linhas, linhas de data). Só contagens, nenhum conteúdo."""
    return {
        nome: (len(linhas), sum(1 for linha in linhas if _DATA.match(linha)))
        for nome, linhas in _secoes(texto_do_pdf(arquivo), "").items()
    }


def completar(dados: DadosLinkedIn, do_pdf: DadosLinkedIn, nome_pdf: str) -> None:
    """Preenche com o PDF só o que o export não trouxe. O export tem prioridade."""
    for campo in ("experiencias", "formacoes", "habilidades", "idiomas", "certificacoes"):
        if not getattr(dados, campo) and getattr(do_pdf, campo):
            setattr(dados, campo, getattr(do_pdf, campo))
    if not dados.resumo:
        dados.resumo = do_pdf.resumo
    dados.arquivos_lidos.append(nome_pdf)
