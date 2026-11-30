"""Gravação de arquivos com dados pessoais (perfil, CVs, candidaturas).

Grava num arquivo temporário e troca de uma vez: se faltar energia no meio, a versão
antiga continua inteira. O arquivo nasce com permissão só do dono (no Linux/Mac; no
Windows vale a permissão da pasta, conferida por `verificar`).
"""

import os
from pathlib import Path


def gravar_privado(caminho: Path, dados: bytes) -> None:
    caminho.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporario = caminho.with_name(caminho.name + ".novo")
    descritor = os.open(temporario, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descritor, "wb") as f:
        f.write(dados)
    os.replace(temporario, caminho)
