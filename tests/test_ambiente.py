from pathlib import Path

from agente_vagas.seguranca.ambiente import (
    acesso_de_outros,
    contas_com_acesso_icacls,
    pasta_sincronizada,
)


def test_detecta_onedrive() -> None:
    assert pasta_sincronizada(Path("C:/Users/maria/OneDrive/Documentos/agente-vagas")) == (
        "onedrive"
    )


def test_pasta_comum_nao_e_sincronizada() -> None:
    assert pasta_sincronizada(Path("/projetos/agente-vagas")) is None


def test_le_saida_do_icacls() -> None:
    saida = (
        ".env DESKTOP-1\\maria:(R,W)\n"
        "     BUILTIN\\Usuários:(RX)\n\n"
        "Successfully processed 1 files; Failed processing 0 files\n"
    )
    assert contas_com_acesso_icacls(saida, ".env") == ["DESKTOP-1\\maria", "BUILTIN\\Usuários"]


def test_permissao_aberta_detectada_no_linux(tmp_path: Path) -> None:
    import sys

    arquivo = tmp_path / ".env"
    arquivo.write_text("x")
    if sys.platform == "win32":
        return  # no Windows a verificação usa o icacls (testada acima)
    arquivo.chmod(0o644)
    assert acesso_de_outros(arquivo) == ["grupo", "outros"]
    arquivo.chmod(0o600)
    assert acesso_de_outros(arquivo) == []
