"""Leitura do export oficial do LinkedIn (o .zip que o LinkedIn manda por e-mail).

Segurança:
- O ZIP é lido direto da memória: nada é descompactado no disco, então nenhum
  arquivo com caminho malicioso (`../../`) consegue ser gravado fora da pasta.
- Só lemos uma lista fixa de arquivos do perfil. Mensagens, conexões, convites e
  anúncios do export são ignorados (mínimo privilégio).
- Cada arquivo tem limite de tamanho, medido ao ler (o tamanho declarado no ZIP pode
  mentir). Isso impede uma "bomba de ZIP" de travar o computador.
"""

import csv
import io
import zipfile
from collections.abc import Iterator
from pathlib import Path, PurePosixPath

from agente_vagas.perfil.modelo import (
    Certificacao,
    Contato,
    Experiencia,
    Formacao,
    Idioma,
    Projeto,
)
from agente_vagas.seguranca.texto_externo import limpar

LIMITE_ARQUIVO_BYTES = 10 * 1024 * 1024
LIMITE_CAMPO = 10_000

ARQUIVOS = (
    "Profile.csv",
    "Email Addresses.csv",
    "PhoneNumbers.csv",
    "Positions.csv",
    "Education.csv",
    "Skills.csv",
    "Certifications.csv",
    "Languages.csv",
    "Projects.csv",
    "Courses.csv",
)


class ErroExport(Exception):
    """O arquivo não é um export do LinkedIn que conseguimos ler com segurança."""


class DadosLinkedIn:
    """Campos do perfil extraídos do export."""

    def __init__(self) -> None:
        self.contato = Contato()
        self.titulo = ""
        self.resumo = ""
        self.setor = ""
        self.experiencias: list[Experiencia] = []
        self.formacoes: list[Formacao] = []
        self.habilidades: list[str] = []
        self.certificacoes: list[Certificacao] = []
        self.idiomas: list[Idioma] = []
        self.projetos: list[Projeto] = []
        self.cursos: list[str] = []
        self.arquivos_lidos: list[str] = []
        self.avisos: list[str] = []

    @property
    def parcial(self) -> bool:
        """O LinkedIn manda primeiro um ZIP parcial, sem experiências nem formação."""
        return not {"Positions.csv", "Education.csv"} & set(self.arquivos_lidos)


def _ler_membro(zf: zipfile.ZipFile, info: zipfile.ZipInfo, limite: int) -> str:
    if info.file_size > limite:
        raise ErroExport(f"{info.filename} é grande demais ({info.file_size} bytes).")
    with zf.open(info) as f:
        conteudo = f.read(limite + 1)
    if len(conteudo) > limite:
        raise ErroExport(f"{info.filename} passou do limite de {limite} bytes ao descompactar.")
    return conteudo.decode("utf-8-sig", errors="replace")


def _linhas(texto: str, coluna_obrigatoria: str) -> Iterator[dict[str, str]]:
    """Linhas do CSV como dicionário. Pula o aviso ("Notes:") que o LinkedIn põe no topo."""
    leitor = csv.reader(io.StringIO(texto))
    cabecalho: list[str] | None = None
    for linha in leitor:
        if cabecalho is None:
            if coluna_obrigatoria in [c.strip() for c in linha]:
                cabecalho = [c.strip() for c in linha]
            continue
        if not any(c.strip() for c in linha):
            continue
        yield {
            nome: limpar(valor.strip(), LIMITE_CAMPO)
            for nome, valor in zip(cabecalho, linha, strict=False)
        }


def _tem_cabecalho(texto: str, coluna_obrigatoria: str) -> bool:
    return any(
        coluna_obrigatoria in [c.strip() for c in linha] for linha in csv.reader(io.StringIO(texto))
    )


# Arquivos essenciais para CV e análise ATS: se faltarem, a pessoa usuária é avisada.
_ESSENCIAIS = {
    "Positions.csv": "Company Name",
    "Education.csv": "School Name",
    "Skills.csv": "Name",
}


def _primeira_linha_util(texto: str) -> str:
    """Linha de cabeçalho (nomes das colunas), pulando o aviso "Notes:" do LinkedIn."""
    linhas = texto.splitlines()
    if linhas and linhas[0].strip().lower().startswith("notes"):
        vazias = [i for i, linha in enumerate(linhas) if not linha.strip()]
        linhas = linhas[vazias[0] + 1 :] if vazias else []
    return linhas[0].strip() if linhas else ""


def diagnosticar(arquivo: Path, *, limite: int = LIMITE_ARQUIVO_BYTES) -> list[tuple[str, str]]:
    """Nome de cada arquivo do ZIP e, nos .csv, só a linha com os nomes das colunas.

    Não mostra nenhum dado pessoal: serve para descobrir por que algo não foi lido.
    """
    try:
        zf = zipfile.ZipFile(arquivo)
    except (zipfile.BadZipFile, OSError) as erro:
        raise ErroExport(f"{arquivo.name} não é um arquivo .zip válido.") from erro
    resultado: list[tuple[str, str]] = []
    with zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            colunas = ""
            if info.filename.lower().endswith(".csv") and not info.flag_bits & 0x1:
                try:
                    colunas = _primeira_linha_util(_ler_membro(zf, info, limite))
                except ErroExport as erro:
                    colunas = str(erro)
            resultado.append((info.filename, limpar(colunas, 300)))
    return resultado


def _separar(texto: str) -> list[str]:
    return [p.strip() for p in texto.replace(";", ",").split(",") if p.strip()]


def ler_export(arquivo: Path, *, limite: int = LIMITE_ARQUIVO_BYTES) -> DadosLinkedIn:
    try:
        zf = zipfile.ZipFile(arquivo)
    except (zipfile.BadZipFile, OSError) as erro:
        raise ErroExport(f"{arquivo.name} não é um arquivo .zip válido.") from erro

    dados = DadosLinkedIn()
    with zf:
        por_nome = {
            PurePosixPath(i.filename).name.lower(): i for i in zf.infolist() if not i.is_dir()
        }
        textos: dict[str, str] = {}
        for nome in ARQUIVOS:
            info = por_nome.get(nome.lower())
            if info is None:
                continue
            if info.flag_bits & 0x1:
                raise ErroExport("O ZIP está protegido por senha. Use o arquivo original.")
            textos[nome] = _ler_membro(zf, info, limite)
            dados.arquivos_lidos.append(nome)

    if "Profile.csv" not in textos and "Positions.csv" not in textos:
        raise ErroExport(
            f"{arquivo.name} não parece um export do LinkedIn (sem Profile.csv e Positions.csv)."
        )

    for nome_arquivo, coluna in _ESSENCIAIS.items():
        if nome_arquivo not in textos:
            dados.avisos.append(f"{nome_arquivo} não está no ZIP")
        elif not _tem_cabecalho(textos[nome_arquivo], coluna):
            dados.avisos.append(f"{nome_arquivo}: colunas não reconhecidas (falta '{coluna}')")

    for linha in _linhas(textos.get("Profile.csv", ""), "First Name"):
        nome = f"{linha.get('First Name', '')} {linha.get('Last Name', '')}".strip()
        dados.contato.nome = nome
        dados.contato.localizacao = linha.get("Geo Location", "")
        dados.contato.sites = _separar(linha.get("Websites", ""))
        dados.titulo = linha.get("Headline", "")
        dados.resumo = linha.get("Summary", "")
        dados.setor = linha.get("Industry", "")
        break

    dados.contato.emails = [
        e
        for linha in _linhas(textos.get("Email Addresses.csv", ""), "Email Address")
        if (e := linha.get("Email Address", ""))
    ]
    dados.contato.telefones = [
        n
        for linha in _linhas(textos.get("PhoneNumbers.csv", ""), "Number")
        if (n := linha.get("Number", ""))
    ]
    dados.experiencias = [
        Experiencia(
            empresa=linha.get("Company Name", ""),
            cargo=linha.get("Title", ""),
            descricao=linha.get("Description", ""),
            local=linha.get("Location", ""),
            inicio=linha.get("Started On", ""),
            fim=linha.get("Finished On", ""),
        )
        for linha in _linhas(textos.get("Positions.csv", ""), "Company Name")
    ]
    dados.formacoes = [
        Formacao(
            instituicao=linha.get("School Name", ""),
            curso=linha.get("Degree Name", ""),
            inicio=linha.get("Start Date", ""),
            fim=linha.get("End Date", ""),
            notas=linha.get("Notes", ""),
            atividades=linha.get("Activities", ""),
        )
        for linha in _linhas(textos.get("Education.csv", ""), "School Name")
    ]
    dados.habilidades = [
        h for linha in _linhas(textos.get("Skills.csv", ""), "Name") if (h := linha.get("Name"))
    ]
    dados.certificacoes = [
        Certificacao(
            nome=linha.get("Name", ""),
            emissor=linha.get("Authority", ""),
            inicio=linha.get("Started On", ""),
            fim=linha.get("Finished On", ""),
            url=linha.get("Url", ""),
        )
        for linha in _linhas(textos.get("Certifications.csv", ""), "Name")
    ]
    dados.idiomas = [
        Idioma(nome=linha.get("Name", ""), nivel=linha.get("Proficiency", ""))
        for linha in _linhas(textos.get("Languages.csv", ""), "Name")
    ]
    dados.projetos = [
        Projeto(
            titulo=linha.get("Title", ""),
            descricao=linha.get("Description", ""),
            url=linha.get("Url", ""),
            inicio=linha.get("Started On", ""),
            fim=linha.get("Finished On", ""),
        )
        for linha in _linhas(textos.get("Projects.csv", ""), "Title")
    ]
    dados.cursos = [
        c for linha in _linhas(textos.get("Courses.csv", ""), "Name") if (c := linha.get("Name"))
    ]
    return dados
