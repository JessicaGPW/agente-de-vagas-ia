"""Grava o CV em DOCX e PDF, num layout que os sistemas ATS leem bem (ADR-0017).

Uma coluna, sem tabelas, sem caixas de texto, sem imagens e com títulos de seção
comuns ("Experiência", "Formação"): é o formato que os leitores de ATS menos erram.
Os arquivos têm dados pessoais (contatos): ficam só em `cvs/`, fora do Git, e são
criados com permissão só do dono.
"""

import io
import re
import unicodedata
from pathlib import Path

from docx import Document
from docx.shared import Cm, Pt
from fpdf import FPDF

from agente_vagas.cv.redator import CV, ItemCV
from agente_vagas.seguranca.arquivos import gravar_privado
from agente_vagas.seguranca.texto_externo import limpar

TITULOS = {
    "pt": {
        "resumo": "Resumo",
        "competencias": "Competências",
        "experiencias": "Experiência",
        "formacoes": "Formação",
        "certificacoes": "Certificações",
        "cursos": "Cursos",
        "idiomas": "Idiomas",
        "projetos": "Projetos",
    },
    "en": {
        "resumo": "Summary",
        "competencias": "Skills",
        "experiencias": "Experience",
        "formacoes": "Education",
        "certificacoes": "Certifications",
        "cursos": "Courses",
        "idiomas": "Languages",
        "projetos": "Projects",
    },
}

# Fontes com acentos e símbolos. Arial existe em todo Windows e macOS; as outras, no Linux.
FONTES_PDF = (
    (Path("C:/Windows/Fonts/arial.ttf"), Path("C:/Windows/Fonts/arialbd.ttf")),
    (
        Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
    ),
    (
        Path("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"),
        Path("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
    ),
    (
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ),
)


def nome_base(empresa: str, titulo: str, data: str) -> str:
    """Nome de arquivo seguro: só letras sem acento, números e hífen."""
    texto = unicodedata.normalize("NFKD", f"{empresa} {titulo}").encode("ascii", "ignore")
    slug = re.sub(r"[^a-z0-9]+", "-", texto.decode().lower()).strip("-")[:60].strip("-")
    return f"{data}_{slug or 'vaga'}"


def _linha_contato(cv: CV) -> str:
    c = cv.contato
    partes = [*c.emails[:1], *c.telefones[:1], c.localizacao, *c.sites[:2]]
    return " | ".join(limpar(p, 120) for p in partes if p)


def _cabecalho_item(item: ItemCV) -> tuple[str, str]:
    """('Cargo | Empresa', 'período') para escrever numa linha."""
    titulo = " | ".join(limpar(x, 200) for x in (item.titulo, item.detalhe) if x)
    return titulo, limpar(item.periodo, 60)


def _secoes(cv: CV) -> list[tuple[str, list[ItemCV] | list[str] | str]]:
    t = TITULOS[cv.idioma]
    secoes: list[tuple[str, list[ItemCV] | list[str] | str]] = [
        (t["resumo"], cv.resumo),
        (t["competencias"], ", ".join(cv.competencias)),
        (t["experiencias"], cv.experiencias),
        (t["formacoes"], cv.formacoes),
        (t["certificacoes"], cv.certificacoes),
        (t["cursos"], cv.cursos),
        (t["idiomas"], ", ".join(cv.idiomas)),
        (t["projetos"], cv.projetos),
    ]
    return [(nome, conteudo) for nome, conteudo in secoes if conteudo]


def docx_bytes(cv: CV) -> bytes:
    doc = Document()
    for secao in doc.sections:
        secao.top_margin = secao.bottom_margin = Cm(1.8)
        secao.left_margin = secao.right_margin = Cm(2.0)
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    nome = limpar(cv.contato.nome, 120)
    doc.core_properties.author = nome
    doc.core_properties.last_modified_by = nome
    doc.core_properties.title = f"{nome} - {limpar(cv.titulo, 120)}"
    doc.core_properties.comments = ""

    doc.add_heading(nome, level=0)
    doc.add_paragraph(_linha_contato(cv))
    if cv.titulo:
        doc.add_paragraph().add_run(limpar(cv.titulo, 120)).bold = True

    for titulo_secao, conteudo in _secoes(cv):
        doc.add_heading(titulo_secao, level=1)
        if isinstance(conteudo, str):
            doc.add_paragraph(limpar(conteudo))
            continue
        for item in conteudo:
            if isinstance(item, str):
                doc.add_paragraph(limpar(item, 200), style="List Bullet")
                continue
            cabecalho, periodo = _cabecalho_item(item)
            paragrafo = doc.add_paragraph()
            paragrafo.add_run(cabecalho).bold = True
            if periodo:
                paragrafo.add_run(f"  ({periodo})")
            for destaque in item.destaques:
                doc.add_paragraph(limpar(destaque, 300), style="List Bullet")
    saida = io.BytesIO()
    doc.save(saida)
    return saida.getvalue()


class _PDF(FPDF):
    def __init__(self) -> None:
        super().__init__(format="A4")
        self.set_margins(18, 16, 18)
        self.set_auto_page_break(True, margin=16)
        self.marcador = "-"
        for regular, negrito in FONTES_PDF:
            if regular.exists() and negrito.exists():
                self.add_font("cv", "", str(regular))
                self.add_font("cv", "B", str(negrito))
                self.fonte = "cv"
                self.marcador = "•"
                return
        self.fonte = "helvetica"  # sem acento fora do Latin-1: ver _texto

    def _texto(self, texto: str) -> str:
        texto = limpar(texto)
        if self.fonte != "helvetica":
            return texto
        # Fonte básica do PDF só tem Latin-1: troca o resto pelo parecido ou por '?'.
        trocas = {"•": "-", "–": "-", "—": "-", "“": '"', "”": '"', "‘": "'", "’": "'"}
        texto = "".join(trocas.get(c, c) for c in texto.replace("…", "..."))
        return texto.encode("latin-1", "replace").decode("latin-1")

    def escrever(self, texto: str, tamanho: float = 10, estilo: str = "") -> None:
        self.set_font(self.fonte, estilo, tamanho)
        self.multi_cell(0, tamanho * 0.5, self._texto(texto), new_x="LMARGIN", new_y="NEXT")

    def titulo_secao(self, texto: str) -> None:
        self.ln(2.5)
        self.escrever(texto.upper(), 11, "B")
        y = self.get_y()
        self.line(self.l_margin, y, self.w - self.r_margin, y)
        self.ln(1.5)

    def item(self, item: ItemCV) -> None:
        cabecalho, periodo = _cabecalho_item(item)
        self.escrever(cabecalho + (f"  ({periodo})" if periodo else ""), 10, "B")
        for destaque in item.destaques:
            self.marcado(destaque)
        self.ln(1)

    def marcado(self, texto: str) -> None:
        self.set_x(self.l_margin + 3)
        self.set_font(self.fonte, "", 10)
        linha = self._texto(f"{self.marcador} {limpar(texto, 300)}")
        self.multi_cell(0, 5, linha, new_x="LMARGIN", new_y="NEXT")


def pdf_bytes(cv: CV) -> bytes:
    pdf = _PDF()
    nome = limpar(cv.contato.nome, 120)
    pdf.set_title(f"{nome} - {limpar(cv.titulo, 120)}")
    pdf.set_author(nome)
    pdf.add_page()
    pdf.escrever(nome, 18, "B")
    pdf.escrever(_linha_contato(cv), 9.5)
    if cv.titulo:
        pdf.ln(1)
        pdf.escrever(cv.titulo, 11.5, "B")
    for titulo_secao, conteudo in _secoes(cv):
        pdf.titulo_secao(titulo_secao)
        if isinstance(conteudo, str):
            pdf.escrever(conteudo)
            continue
        for item in conteudo:
            if isinstance(item, str):
                pdf.marcado(item)
            else:
                pdf.item(item)
    return bytes(pdf.output())


def gravar_cv(cv: CV, pasta: Path, base: str) -> tuple[Path, Path]:
    docx, pdf = pasta / f"{base}.docx", pasta / f"{base}.pdf"
    gravar_privado(docx, docx_bytes(cv))
    gravar_privado(pdf, pdf_bytes(cv))
    return docx, pdf
