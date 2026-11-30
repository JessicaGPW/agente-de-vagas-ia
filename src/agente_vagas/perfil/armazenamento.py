"""Grava e lê o perfil-mestre cifrado (`dados/perfil.enc`).

O arquivo em disco é ilegível sem a CHAVE_CRIPTOGRAFIA do .env. Se alguém alterar
um único byte, a leitura falha (o Fernet detecta adulteração).
"""

from pathlib import Path

from agente_vagas.perfil.modelo import PerfilMestre
from agente_vagas.seguranca.arquivos import gravar_privado
from agente_vagas.seguranca.cripto import Cofre


def salvar_perfil(perfil: PerfilMestre, arquivo: Path, cofre: Cofre) -> None:
    gravar_privado(arquivo, cofre.cifrar(perfil.model_dump_json()).encode("ascii"))


def carregar_perfil(arquivo: Path, cofre: Cofre) -> PerfilMestre:
    return PerfilMestre.model_validate_json(cofre.decifrar(arquivo.read_text(encoding="ascii")))
