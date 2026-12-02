"""Configuração compartilhada dos testes."""

from collections.abc import Iterator

import pytest

from agente_vagas.config import Configuracao, ConfiguracaoPortao, obter_configuracao


@pytest.fixture(autouse=True)
def ambiente_isolado(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Remove variáveis e arquivos .env do computador que poderiam interferir nos testes.

    O VS Code (e outros programas) pode carregar o .env real como variáveis de
    ambiente do terminal, e variáveis de ambiente têm prioridade sobre o arquivo
    .env do teste. Sem esta limpeza, o resultado do teste dependeria do
    computador em que ele roda.
    """
    # O mesmo vale para os arquivos: sem isto, todo teste lia o .env e o .env.portao reais
    # (Telegram e chaves de IA de verdade). Teste que precisa de arquivo passa `_env_file=`.
    for classe in (Configuracao, ConfiguracaoPortao):
        monkeypatch.setitem(classe.model_config, "env_file", None)
    for campo in {*Configuracao.model_fields, *ConfiguracaoPortao.model_fields}:
        monkeypatch.delenv(campo.upper(), raising=False)
        monkeypatch.delenv(campo, raising=False)
    obter_configuracao.cache_clear()
    yield
    obter_configuracao.cache_clear()
