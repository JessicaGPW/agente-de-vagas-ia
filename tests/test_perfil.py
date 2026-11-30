"""Testes do perfil-mestre (Etapa 3) com um export falso do LinkedIn e GitHub simulado."""

import base64
import json
import zipfile
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from agente_vagas.cli import main
from agente_vagas.config import Configuracao
from agente_vagas.perfil.armazenamento import carregar_perfil, salvar_perfil
from agente_vagas.perfil.github import buscar_github
from agente_vagas.perfil.linkedin import ErroExport, diagnosticar, ler_export
from agente_vagas.perfil.modelo import PerfilMestre
from agente_vagas.seguranca.cripto import Cofre, ErroCriptografia, gerar_chave
from agente_vagas.seguranca.rede import cliente_restrito

PROFILE = (
    "First Name,Last Name,Maiden Name,Headline,Summary,Industry,Geo Location,Websites\n"
    'Maria,Teste,,Engenheira de IA,"Trabalho com\nPython e RAG",TI,"Rio de Janeiro, BR",'
    '"[PORTFOLIO:https://exemplo.dev]"\n'
)
POSITIONS = (
    "Company Name,Title,Description,Location,Started On,Finished On\n"
    'Empresa A,Analista de Dados,"Criei pipelines\x1b[2J em Python",Remoto,Jan 2022,\n'
    "Empresa B,Estagiária,,Rio,Mar 2020,Dez 2021\n"
)
EMAILS = "Email Address,Confirmed,Primary,Updated On\nmaria@exemplo.com,Yes,Yes,2020\n"
# O LinkedIn coloca um aviso antes do cabeçalho em alguns arquivos.
SKILLS = 'Notes:\n"Este arquivo contém suas competências"\n\nName\nPython\nSQL\n'
EDUCATION = (
    "School Name,Start Date,End Date,Notes,Degree Name,Activities\n"
    "UFRJ,2016,2021,,Bacharelado em Engenharia,\n"
)


def _export(pasta: Path, extras: dict[str, str] | None = None) -> Path:
    arquivo = pasta / "Basic_LinkedInDataExport.zip"
    with zipfile.ZipFile(arquivo, "w") as zf:
        zf.writestr("Profile.csv", PROFILE)
        zf.writestr("Positions.csv", POSITIONS)
        zf.writestr("Email Addresses.csv", EMAILS)
        zf.writestr("Skills.csv", SKILLS)
        zf.writestr("Education.csv", EDUCATION)
        zf.writestr("messages.csv", "CONVERSATION ID,CONTENT\n1,conversa privada\n")
        for nome, conteudo in (extras or {}).items():
            zf.writestr(nome, conteudo)
    return arquivo


def test_le_campos_do_export(tmp_path: Path) -> None:
    dados = ler_export(_export(tmp_path))

    assert dados.contato.nome == "Maria Teste"
    assert dados.contato.emails == ["maria@exemplo.com"]
    assert dados.titulo == "Engenheira de IA"
    assert dados.resumo == "Trabalho com\nPython e RAG"
    assert [e.empresa for e in dados.experiencias] == ["Empresa A", "Empresa B"]
    assert dados.experiencias[0].fim == ""  # emprego atual
    assert dados.habilidades == ["Python", "SQL"]
    assert dados.formacoes[0].curso == "Bacharelado em Engenharia"


def test_ignora_arquivos_fora_da_lista(tmp_path: Path) -> None:
    dados = ler_export(_export(tmp_path))
    assert "messages.csv" not in dados.arquivos_lidos
    assert "conversa privada" not in repr(vars(dados))


def test_remove_caracteres_de_controle(tmp_path: Path) -> None:
    dados = ler_export(_export(tmp_path))
    assert "\x1b" not in dados.experiencias[0].descricao


def test_bomba_de_zip_e_barrada(tmp_path: Path) -> None:
    arquivo = tmp_path / "bomba.zip"
    with zipfile.ZipFile(arquivo, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("Profile.csv", PROFILE + "x" * 5000)
    with pytest.raises(ErroExport, match="grande demais"):
        ler_export(arquivo, limite=1000)


def test_arquivo_que_nao_e_zip(tmp_path: Path) -> None:
    falso = tmp_path / "falso.zip"
    falso.write_text("não sou zip")
    with pytest.raises(ErroExport, match="não é um arquivo .zip"):
        ler_export(falso)


def test_zip_que_nao_e_do_linkedin(tmp_path: Path) -> None:
    arquivo = tmp_path / "outro.zip"
    with zipfile.ZipFile(arquivo, "w") as zf:
        zf.writestr("fotos.txt", "nada")
    with pytest.raises(ErroExport, match="não parece um export"):
        ler_export(arquivo)


REPOS = [
    {
        "name": "agente-rag",
        "description": "RAG com Python",
        "language": "Python",
        "topics": ["rag", "llm"],
        "html_url": "https://github.com/maria/agente-rag",
        "stargazers_count": 3,
        "pushed_at": "2026-10-01T00:00:00Z",
        "fork": False,
    },
    {"name": "projeto-de-outra-pessoa", "fork": True},
]


def _cliente_github(readme_status: int = 200) -> tuple[httpx.Client, list[httpx.Request]]:
    registro: list[httpx.Request] = []

    def responder(req: httpx.Request) -> httpx.Response:
        registro.append(req)
        if req.url.path.endswith("/readme"):
            conteudo = base64.b64encode("# Olá\nSou Maria".encode()).decode()
            return httpx.Response(readme_status, text=json.dumps({"content": conteudo}))
        return httpx.Response(200, text=json.dumps(REPOS))

    cliente = cliente_restrito(
        frozenset({"api.github.com"}), transporte=httpx.MockTransport(responder)
    )
    return cliente, registro


def test_github_ignora_forks_e_le_readme() -> None:
    cliente, registro = _cliente_github()
    gh = buscar_github(cliente, "maria", token="t0ken")

    assert [r.nome for r in gh.repositorios] == ["agente-rag"]
    assert gh.repositorios[0].topicos == ["rag", "llm"]
    assert gh.readme_perfil == "# Olá\nSou Maria"
    assert registro[0].headers["Authorization"] == "Bearer t0ken"


def test_github_sem_readme_de_perfil() -> None:
    cliente, _ = _cliente_github(readme_status=404)
    assert buscar_github(cliente, "maria").readme_perfil == ""


@pytest.mark.parametrize("usuario", ["x/../orgs", "maria?x=1", "", "a" * 40])
def test_github_recusa_usuario_invalido(usuario: str) -> None:
    cliente, registro = _cliente_github()
    with pytest.raises(ValueError, match="inválido"):
        buscar_github(cliente, usuario)
    assert registro == []


def _perfil() -> PerfilMestre:
    perfil = PerfilMestre(importado_em=datetime.now(UTC), titulo="Engenheira de IA")
    perfil.contato.nome = "Maria Teste"
    return perfil


def test_perfil_fica_cifrado_em_disco(tmp_path: Path) -> None:
    arquivo = tmp_path / "dados" / "perfil.enc"
    cofre = Cofre([gerar_chave()])
    salvar_perfil(_perfil(), arquivo, cofre)

    assert "Maria" not in arquivo.read_text()
    assert carregar_perfil(arquivo, cofre).contato.nome == "Maria Teste"
    assert not list(arquivo.parent.glob("*.novo"))


def test_perfil_com_chave_errada_nao_abre(tmp_path: Path) -> None:
    arquivo = tmp_path / "perfil.enc"
    salvar_perfil(_perfil(), arquivo, Cofre([gerar_chave()]))
    with pytest.raises(ErroCriptografia):
        carregar_perfil(arquivo, Cofre([gerar_chave()]))


def test_comandos_importar_e_ver_sem_mostrar_contatos(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    exports = tmp_path / "exports"
    exports.mkdir()
    _export(exports)
    monkeypatch.setenv("CHAVE_CRIPTOGRAFIA", gerar_chave())
    monkeypatch.setenv("PASTA_EXPORTS", str(exports))
    monkeypatch.setenv("ARQUIVO_PERFIL", str(tmp_path / "dados" / "perfil.enc"))

    assert main(["perfil", "importar", "--sem-github"]) == 0
    assert main(["perfil", "ver"]) == 0
    saida = capsys.readouterr().out

    assert "Analista de Dados | Empresa A | Jan 2022 a atual" in saida
    assert "1 e-mail(s)" in saida
    assert "maria@exemplo.com" not in saida
    assert "Maria Teste" not in saida


def test_importar_sem_chave_para(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # Ignora o .env real do computador, que normalmente tem a chave.
    sem_env = Configuracao(_env_file=None, pasta_exports=tmp_path)
    monkeypatch.setattr("agente_vagas.cli.obter_configuracao", lambda: sem_env)
    assert main(["perfil", "importar"]) == 1
    assert "CHAVE_CRIPTOGRAFIA" in capsys.readouterr().out


def test_avisa_quando_falta_arquivo_essencial(tmp_path: Path) -> None:
    arquivo = tmp_path / "basico.zip"
    with zipfile.ZipFile(arquivo, "w") as zf:
        zf.writestr("Profile.csv", PROFILE)
        zf.writestr("Positions.csv", "Empresa,Cargo\nEmpresa A,Analista\n")
    avisos = ler_export(arquivo).avisos

    assert "Education.csv não está no ZIP" in avisos
    assert any(a.startswith("Positions.csv: colunas não reconhecidas") for a in avisos)


def test_diagnostico_mostra_so_nomes_e_colunas(tmp_path: Path) -> None:
    itens = dict(diagnosticar(_export(tmp_path)))

    assert itens["Positions.csv"].startswith("Company Name,Title")
    assert itens["Skills.csv"] == "Name"  # pulou o aviso "Notes:"
    texto = repr(itens)
    assert "Empresa A" not in texto
    assert "maria@exemplo.com" not in texto


def test_reconhece_zip_parcial_do_linkedin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    exports = tmp_path / "exports"
    exports.mkdir()
    with zipfile.ZipFile(exports / "parcial.zip", "w") as zf:
        zf.writestr("Profile.csv", PROFILE)
        zf.writestr("Invitations.csv", "From,To\n")
    monkeypatch.setenv("CHAVE_CRIPTOGRAFIA", gerar_chave())
    monkeypatch.setenv("PASTA_EXPORTS", str(exports))
    monkeypatch.setenv("ARQUIVO_PERFIL", str(tmp_path / "perfil.enc"))

    assert ler_export(exports / "parcial.zip").parcial
    assert main(["perfil", "importar", "--sem-github"]) == 0
    assert "PARCIAL" in capsys.readouterr().out
    assert not ler_export(_export(tmp_path)).parcial
