"""Camada 6: criptografia de dados pessoais.

Usa Fernet (AES-128-CBC + HMAC-SHA256) da biblioteca `cryptography`:
cifra e também detecta se alguém alterou o dado.
Suporta rotação de chaves: a primeira chave cifra, todas decifram.
"""

from collections.abc import Sequence

from cryptography.fernet import Fernet, InvalidToken, MultiFernet


class ErroCriptografia(Exception):
    """Dado não pôde ser decifrado (chave errada ou dado adulterado)."""


def gerar_chave() -> str:
    return Fernet.generate_key().decode()


class Cofre:
    def __init__(self, chaves: Sequence[str]) -> None:
        if not chaves:
            raise ValueError("Informe ao menos uma chave de criptografia.")
        self._fernet = MultiFernet([Fernet(c.encode()) for c in chaves])

    def cifrar(self, texto: str) -> str:
        return self._fernet.encrypt(texto.encode("utf-8")).decode("ascii")

    def decifrar(self, cifrado: str) -> str:
        try:
            return self._fernet.decrypt(cifrado.encode("ascii")).decode("utf-8")
        except InvalidToken as erro:
            raise ErroCriptografia("Chave incorreta ou dado adulterado.") from erro

    def recifrar(self, cifrado: str) -> str:
        """Recifra com a chave mais nova (usado ao trocar a chave)."""
        return self._fernet.rotate(cifrado.encode("ascii")).decode("ascii")
