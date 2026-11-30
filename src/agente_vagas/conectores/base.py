"""Contrato que todo conector de site de vagas segue.

Adicionar um site novo = criar uma classe que cumpre este contrato e incluir
o domínio dele em config/dominios_permitidos.toml. Nada mais muda.
"""

from collections.abc import Set
from typing import Protocol

from agente_vagas.dominio.vaga import Vaga


class Conector(Protocol):
    nome: str
    dominios: tuple[str, ...]

    def buscar_vagas(self, ja_vistas: Set[str] = frozenset()) -> list[Vaga]:
        """Devolve as vagas abertas no momento, no formato padrão.

        `ja_vistas` traz as `chave_unica` de vagas já conhecidas: para elas o
        conector não baixa a descrição de novo (economia de requisições e tokens).
        """
        ...
