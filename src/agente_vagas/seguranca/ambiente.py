"""Verificações do computador onde o projeto roda (usadas pelo comando `verificar`).

1. Pasta sincronizada com a nuvem: se o projeto estiver dentro do OneDrive, Dropbox,
   Google Drive ou iCloud, o `.env` (com as chaves) e a pasta `exports/` (com o export
   do LinkedIn) seriam copiados para a nuvem sem você perceber. No Windows 11 a pasta
   Documentos costuma ficar dentro do OneDrive por padrão.
2. Permissões: o `.env` e as pastas de dados pessoais devem ser legíveis só pelo seu
   usuário. Se outra conta do computador (ou um grupo como "Usuários") tiver acesso,
   avisamos para rodar `scripts\\configurar.ps1` de novo.
"""

import getpass
import os
import stat

# subprocess: usado só para chamar o icacls do próprio Windows, com caminho fixo e sem shell.
import subprocess  # nosec B404
import sys
from pathlib import Path

_SINCRONIZADAS = ("onedrive", "dropbox", "google drive", "googledrive", "icloud", "megasync")


def pasta_sincronizada(caminho: Path) -> str | None:
    """Nome do serviço de nuvem se o caminho estiver dentro de uma pasta sincronizada."""
    partes = [p.lower() for p in caminho.resolve().parts]
    for parte in partes:
        for servico in _SINCRONIZADAS:
            if servico in parte:
                return servico
    return None


def contas_com_acesso_icacls(saida: str, caminho: str) -> list[str]:
    """Extrai as contas/grupos listados pela saída do `icacls` do Windows."""
    contas: list[str] = []
    for linha in saida.splitlines():
        texto = linha.strip()
        if texto.lower().startswith(caminho.lower()):
            texto = texto[len(caminho) :].strip()
        if ":(" in texto:
            contas.append(texto.split(":(", 1)[0].strip())
    return contas


def _acesso_windows(caminho: Path) -> list[str]:
    icacls = Path(os.environ.get("SYSTEMROOT", r"C:\Windows")) / "System32" / "icacls.exe"
    resultado = subprocess.run(  # noqa: S603  # nosec B603
        [str(icacls), str(caminho)], capture_output=True, text=True, errors="replace", check=False
    )
    return contas_com_acesso_icacls(resultado.stdout, str(caminho))


def acesso_de_outros(caminho: Path) -> list[str] | None:
    """Contas além do seu usuário que podem ler o caminho. None se não deu para verificar."""
    if not caminho.exists():
        return None
    if sys.platform == "win32":
        eu = getpass.getuser().lower()
        contas = _acesso_windows(caminho)
        if not contas:
            return None
        return [c for c in contas if c.lower().rsplit("\\", 1)[-1] != eu]
    modo = caminho.stat().st_mode
    abertos = []
    if modo & (stat.S_IRGRP | stat.S_IWGRP):
        abertos.append("grupo")
    if modo & (stat.S_IROTH | stat.S_IWOTH):
        abertos.append("outros")
    return abertos
