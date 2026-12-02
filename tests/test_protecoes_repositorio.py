"""Garante que proteções do repositório não sejam removidas sem querer."""

import subprocess  # nosec B404

import pytest

from agente_vagas.config import RAIZ_PROJETO


def _linhas(arquivo: str) -> set[str]:
    return {linha.strip() for linha in (RAIZ_PROJETO / arquivo).read_text("utf-8").splitlines()}


def test_env_nunca_versionado() -> None:
    assert ".env" in _linhas(".gitignore")


def test_dados_pessoais_nunca_versionados() -> None:
    linhas = _linhas(".gitignore")
    for pasta in ("dados/", "cvs/", "exports/"):
        assert pasta in linhas


def test_env_fora_da_imagem_docker() -> None:
    assert ".env" in _linhas(".dockerignore")


@pytest.mark.parametrize("arquivo", [".gitignore", ".dockerignore"])
def test_arquivo_da_chave_privada_fora_do_git_e_da_imagem(arquivo: str) -> None:
    """A chave que assina aprovações (ADR-0021/0022) não vai para o Git nem para o Docker."""
    assert ".env.*" in _linhas(arquivo)
    assert "!.env.exemplo" in _linhas(arquivo)


def test_banco_so_escuta_localhost() -> None:
    compose = (RAIZ_PROJETO / "docker-compose.yml").read_text("utf-8")
    assert '"127.0.0.1:5432:5432"' in compose


def test_dependencias_travadas_com_hash() -> None:
    """Toda dependência do pyproject precisa estar no requirements.txt com hash (ADR-0009)."""
    import re
    import tomllib

    with (RAIZ_PROJETO / "pyproject.toml").open("rb") as f:
        projeto = tomllib.load(f)["project"]
    nomes = [
        re.split(r"[<>=\[;]", dep)[0].strip().lower()
        for dep in [*projeto["dependencies"], *projeto["optional-dependencies"]["dev"]]
    ]
    for arquivo, esperadas in (
        ("requirements.txt", projeto["dependencies"]),
        ("requirements-dev.txt", nomes),
    ):
        texto = (RAIZ_PROJETO / arquivo).read_text("utf-8").lower()
        for dep in esperadas:
            nome = re.split(r"[<>=\[;]", dep)[0].strip().lower()
            assert re.search(rf"^{re.escape(nome)}==", texto, re.M), f"{nome} fora de {arquivo}"
        # cada pacote ("nome==versão") começa um bloco que precisa ter pelo menos um hash
        blocos = re.split(r"\n(?=[a-z0-9])", texto)
        pacotes = [b for b in blocos if re.match(r"[a-z0-9_.\-]+==", b)]
        assert pacotes
        for bloco in pacotes:
            assert "--hash=sha256:" in bloco, f"sem hash: {bloco.splitlines()[0]}"


def test_acoes_do_ci_fixadas_por_sha() -> None:
    import re

    ci = (RAIZ_PROJETO / ".github" / "workflows" / "ci.yml").read_text("utf-8")
    usos = re.findall(r"uses:\s*(\S+)", ci)
    assert usos
    for uso in usos:
        assert re.search(r"@[0-9a-f]{40}$", uso), f"{uso} não está fixada por SHA"


def test_pastas_de_dados_pessoais_fora_da_imagem_docker() -> None:
    linhas = _linhas(".dockerignore")
    for pasta in ("dados/", "cvs/", "exports/"):
        assert pasta in linhas


def _arquivos_versionados() -> list[str]:
    try:
        saida = subprocess.run(  # noqa: S603  # nosec B603
            ["git", "ls-files"],  # noqa: S607
            cwd=RAIZ_PROJETO,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("Git indisponível")
    return saida.splitlines()


def test_sem_lixo_versionado() -> None:
    """Regra 13: nada de placeholders, temporários ou cópias no repositório."""
    proibidos = (".gitkeep", ".bak", ".tmp", ".orig", "~", ".pyc")
    lixo = [a for a in _arquivos_versionados() if a.lower().endswith(proibidos)]
    assert lixo == [], f"Remova do repositório: {lixo}"


def test_sem_arquivos_vazios_versionados() -> None:
    """Regra 13: arquivo vazio é sinal de sobra. (__init__.py vazio é permitido.)"""
    vazios = [
        a
        for a in _arquivos_versionados()
        if (RAIZ_PROJETO / a).is_file()
        and (RAIZ_PROJETO / a).stat().st_size == 0
        and not a.endswith("__init__.py")
    ]
    assert vazios == [], f"Arquivos vazios: {vazios}"


def test_imagens_docker_fixadas_por_digest() -> None:
    """ADR-0016: imagem por etiqueta muda sozinha; por digest só muda com um PR."""
    import re

    arquivos = {
        "docker-compose.yml": r"image:\s*['\"]?([^'\"\s]+)",
        "Dockerfile": r"^FROM\s+(\S+)",
        ".github/workflows/ci.yml": r"'((?:postgres|python):[^']+)'",
    }
    for arquivo, padrao in arquivos.items():
        texto = (RAIZ_PROJETO / arquivo).read_text("utf-8")
        imagens = re.findall(padrao, texto, flags=re.MULTILINE)
        assert imagens, f"nenhuma imagem encontrada em {arquivo}"
        for imagem in imagens:
            assert re.search(r"@sha256:[0-9a-f]{64}$", imagem), f"{arquivo}: {imagem} sem digest"


def test_scripts_nao_leem_e_gravam_o_mesmo_arquivo_no_mesmo_pipeline() -> None:
    """`Get-Content X | ... | Set-Content X` trava o arquivo no Windows ("sendo usado por
    outro processo") e o configurar.ps1 parava no meio. O certo é `(Get-Content X) | ...`."""
    import re

    padrao = re.compile(
        r'(?<!\()Get-Content\s+"?([^"\s)|]+)"?\s*\|.*\|\s*Set-Content\s+"?\1"?', re.IGNORECASE
    )
    for script in (RAIZ_PROJETO / "scripts").glob("*.ps1"):
        for numero, linha in enumerate(script.read_text("utf-8-sig").splitlines(), 1):
            assert not padrao.search(linha), f"{script.name}:{numero} lê e grava o mesmo arquivo"


def test_todo_script_do_windows_tem_o_do_macos_e_linux() -> None:
    """ADR-0024: quem usa macOS ou Linux tem os mesmos atalhos que quem usa Windows."""
    pasta = RAIZ_PROJETO / "scripts"
    ps1 = {s.stem for s in pasta.glob("*.ps1")}
    sh = {s.stem for s in pasta.glob("*.sh")}
    assert ps1 == sh, f"Sem par: {sorted(ps1 ^ sh)}"


def test_scripts_bash_executaveis_no_git() -> None:
    """Sem o bit de execução no Git, `./scripts/configurar.sh` dá "permission denied" no Mac."""
    try:
        saida = subprocess.run(  # noqa: S603  # nosec B603
            ["git", "ls-files", "-s", "scripts/*.sh"],  # noqa: S607
            cwd=RAIZ_PROJETO,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("Git indisponível")
    linhas = saida.splitlines()
    assert linhas, "nenhum script .sh versionado"
    sem_execucao = [linha.split()[-1] for linha in linhas if not linha.startswith("100755")]
    assert sem_execucao == [], f"Rode: git update-index --chmod=+x {' '.join(sem_execucao)}"
