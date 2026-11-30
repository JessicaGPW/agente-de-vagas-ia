"""Testes da leitura do PDF do perfil do LinkedIn (texto de exemplo, sem dados reais)."""

import sys
import zipfile
from pathlib import Path

import pytest

from agente_vagas.cli import main
from agente_vagas.perfil.linkedin import ErroExport
from agente_vagas.perfil.pdf_linkedin import interpretar_texto, texto_do_pdf
from agente_vagas.seguranca.cripto import gerar_chave

# Ordem em que o texto sai do PDF: primeiro a coluna lateral, depois a principal.
TEXTO = """Contato
maria@exemplo.com
www.linkedin.com/in/maria-teste
Principais competências
Python
SQL
RAG
Idiomas
Inglês (Professional Working)
Português (Native or Bilingual)
Certificações
AWS Cloud Practitioner
Maria Teste
Engenheira de IA | Python
Rio de Janeiro, Brasil
Resumo
Trabalho com dados e IA
generativa há 4 anos.
Experiência
Empresa Alfa
3 anos 2 meses
Engenheira de IA
março de 2024 - Present (1 ano)
Remoto
• Criei agentes com RAG
• Reduzi custos em 30%
Analista de Dados
setembro de 2022 - fevereiro de 2024 (1 ano 6 meses)
Rio de Janeiro, Brasil
Painéis em Power BI.
Empresa Beta
Estagiária de Dados
janeiro de 2021 - agosto de 2022 (1 ano 8 meses)
Rio de Janeiro, Brasil
Page 1 of 2
Formação acadêmica
UFRJ
Bacharelado, Engenharia de Computação · (2016 - 2021)
Curso Online
Especialização em IA · (2023 - 2024)
"""


def test_le_secoes_laterais_ate_o_nome() -> None:
    dados = interpretar_texto(TEXTO, nome="Maria Teste")

    assert dados.habilidades == ["Python", "SQL", "RAG"]
    assert [(i.nome, i.nivel) for i in dados.idiomas] == [
        ("Inglês", "Professional Working"),
        ("Português", "Native or Bilingual"),
    ]
    # A certificação não engole o nome, o título e o local da coluna principal.
    assert [c.nome for c in dados.certificacoes] == ["AWS Cloud Practitioner"]
    assert dados.resumo == "Trabalho com dados e IA generativa há 4 anos."


def test_le_experiencias_com_varios_cargos_na_mesma_empresa() -> None:
    exps = interpretar_texto(TEXTO, nome="Maria Teste").experiencias

    assert [(e.empresa, e.cargo) for e in exps] == [
        ("Empresa Alfa", "Engenheira de IA"),
        ("Empresa Alfa", "Analista de Dados"),
        ("Empresa Beta", "Estagiária de Dados"),
    ]
    assert exps[0].inicio == "março de 2024"
    assert exps[0].fim == ""  # atual
    assert exps[0].local == "Remoto"
    assert exps[0].descricao == "• Criei agentes com RAG\n• Reduzi custos em 30%"
    assert exps[1].fim == "fevereiro de 2024"
    assert exps[1].descricao == "Painéis em Power BI."
    assert "Page 1" not in exps[2].descricao


def test_le_formacao() -> None:
    forms = interpretar_texto(TEXTO).formacoes

    assert [(f.instituicao, f.curso, f.inicio, f.fim) for f in forms] == [
        ("UFRJ", "Bacharelado, Engenharia de Computação", "2016", "2021"),
        ("Curso Online", "Especialização em IA", "2023", "2024"),
    ]


def test_titulos_em_ingles() -> None:
    texto = (
        "Experience\nAcme\nData Analyst\nJanuary 2020 - Present (5 years)\nRemote\n"
        "Education\nMIT\nBSc, Computer Science · (2015 - 2019)\n"
    )
    dados = interpretar_texto(texto)
    assert [(e.empresa, e.cargo, e.fim) for e in dados.experiencias] == [
        ("Acme", "Data Analyst", "")
    ]
    assert dados.formacoes[0].instituicao == "MIT"


def pdf_simples(linhas: list[str]) -> bytes:
    """PDF mínimo de uma página com as linhas dadas (para não depender de arquivo real)."""

    def esc(t: str) -> str:
        return t.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    texto = "BT /F1 9 Tf 40 820 Td 11 TL " + " ".join(f"({esc(x)}) Tj T*" for x in linhas) + " ET"
    stream = texto.encode("cp1252")
    objetos = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ]
    saida = bytearray(b"%PDF-1.4\n")
    posicoes = []
    for n, objeto in enumerate(objetos, 1):
        posicoes.append(len(saida))
        saida += b"%d 0 obj\n" % n + objeto + b"\nendobj\n"
    xref = len(saida)
    saida += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objetos) + 1)
    for pos in posicoes:
        saida += b"%010d 00000 n \n" % pos
    saida += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objetos) + 1,
        xref,
    )
    return bytes(saida)


def _linhas_pdf() -> list[str]:
    # O PDF mínimo usa a fonte padrão, que não tem o caractere "•".
    return [linha.replace("•", "-") for linha in TEXTO.splitlines()]


def test_extrai_texto_do_pdf(tmp_path: Path) -> None:
    arquivo = tmp_path / "Profile.pdf"
    arquivo.write_bytes(pdf_simples(_linhas_pdf()))
    texto = texto_do_pdf(arquivo)
    assert "Formação acadêmica" in texto
    assert len(interpretar_texto(texto).experiencias) == 3


def test_pdf_invalido_ou_grande_demais(tmp_path: Path) -> None:
    falso = tmp_path / "falso.pdf"
    falso.write_text("não sou pdf")
    with pytest.raises(ErroExport):
        texto_do_pdf(falso)
    grande = tmp_path / "grande.pdf"
    grande.write_bytes(pdf_simples(["x"]))
    with pytest.raises(ErroExport, match="grande demais"):
        texto_do_pdf(grande, limite_bytes=10)


def test_importar_zip_parcial_com_pdf(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    exports = tmp_path / "exports"
    exports.mkdir()
    with zipfile.ZipFile(exports / "Basic_LinkedInDataExport.zip", "w") as zf:
        zf.writestr("Profile.csv", "First Name,Last Name,Headline\nMaria,Teste,Engenheira de IA\n")
    (exports / "Profile.pdf").write_bytes(pdf_simples(_linhas_pdf()))
    monkeypatch.setenv("CHAVE_CRIPTOGRAFIA", gerar_chave())
    monkeypatch.setenv("PASTA_EXPORTS", str(exports))
    monkeypatch.setenv("ARQUIVO_PERFIL", str(tmp_path / "perfil.enc"))

    assert main(["perfil", "importar", "--sem-github"]) == 0
    assert main(["perfil", "ver"]) == 0
    assert main(["perfil", "diagnosticar"]) == 0
    saida = capsys.readouterr().out

    assert "3 experiências, 2 formações" in saida
    assert "Analista de Dados | Empresa Alfa" in saida
    assert "Engenheira de IA | Empresa Alfa | março de 2024 a atual" in saida
    assert "AWS Cloud Practitioner" in saida
    assert "experiencia: " in saida and "3 linha(s) de data" in saida
    assert "maria@exemplo.com" not in saida


def test_avisa_quando_falta_o_leitor_de_pdf(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setitem(sys.modules, "pypdf", None)  # simula biblioteca não instalada
    monkeypatch.delitem(sys.modules, "agente_vagas.perfil.pdf_linkedin", raising=False)
    monkeypatch.setenv("CHAVE_CRIPTOGRAFIA", gerar_chave())
    monkeypatch.setenv("PASTA_EXPORTS", str(tmp_path))

    assert main(["perfil", "importar", "--sem-github"]) == 1
    assert "requirements-dev.txt" in capsys.readouterr().out
