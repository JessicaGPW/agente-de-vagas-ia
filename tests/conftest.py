"""Configuração compartilhada dos testes."""

from collections.abc import Iterator

import pytest

from agente_vagas.config import Configuracao, ConfiguracaoPortao, obter_configuracao


@pytest.fixture(autouse=True)
def ambiente_isolado(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Remove variáveis do sistema que poderiam interferir nos testes.

    O VS Code (e outros programas) pode carregar o .env real como variáveis de
    ambiente do terminal, e variáveis de ambiente têm prioridade sobre o arquivo
    .env do teste. Sem esta limpeza, o resultado do teste dependeria do
    computador em que ele roda.
    """
    for campo in {*Configuracao.model_fields, *ConfiguracaoPortao.model_fields}:
        monkeypatch.delenv(campo.upper(), raising=False)
        monkeypatch.delenv(campo, raising=False)
    obter_configuracao.cache_clear()
    yield
    obter_configuracao.cache_clear()
