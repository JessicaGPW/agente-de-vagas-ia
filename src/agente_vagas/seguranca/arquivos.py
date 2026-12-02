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
    # Um temporário que já existia (sobra de queda de energia ou plantado de propósito)
    # é apagado: se fosse um link, a escrita iria para outro lugar; se fosse um arquivo
    # aberto a todos, o CV herdaria essa permissão. O_EXCL garante um arquivo novo nosso.
    temporario.unlink(missing_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    flags |= getattr(os, "O_BINARY", 0)  # Windows: grava os bytes sem trocar quebras de linha
    descritor = os.open(temporario, flags, 0o600)
    with os.fdopen(descritor, "wb") as f:
        f.write(dados)
    os.replace(temporario, caminho)
