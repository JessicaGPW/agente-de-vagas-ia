import logging

import pytest

from agente_vagas.seguranca.logs import FiltroDadosPessoais, mascarar


@pytest.mark.parametrize(
    ("entrada", "proibido", "marcador"),
    [
        ("contato: maria.silva@exemplo.com.br", "maria.silva", "[EMAIL]"),
        ("cpf 123.456.789-09", "123.456.789-09", "[CPF]"),
        ("tel (92) 98765-4321", "98765-4321", "[TELEFONE]"),
        ("chave sk-ant-api03-abcdefghijklmnop", "abcdefghijklmnop", "[CHAVE-API]"),
        ("chave sk-or-v1-abcdefghijklmnop", "abcdefghijklmnop", "[CHAVE-API]"),
        ("token ghp_" + "a" * 36, "a" * 36, "[TOKEN-GITHUB]"),
        ("bot 123456789:" + "A" * 35, "A" * 35, "[TOKEN-TELEGRAM]"),
        # Na URL o token vem colado em "bot" (auditoria da Etapa 6).
        (
            "POST https://api.telegram.org/bot123456789:" + "B" * 35 + "/sendMessage",
            "B" * 35,
            "[TOKEN-TELEGRAM]",
        ),
    ],
)
def test_mascara_dados_pessoais(entrada: str, proibido: str, marcador: str) -> None:
    saida = mascarar(entrada)
    assert proibido not in saida
    assert marcador in saida


def test_texto_comum_nao_muda() -> None:
    assert mascarar("Vaga de Desenvolvedora Python, nota 87") == (
        "Vaga de Desenvolvedora Python, nota 87"
    )


def test_filtro_aplica_em_argumentos_do_log() -> None:
    registro = logging.LogRecord("t", logging.INFO, "", 0, "email=%s", ("a@b.com",), None)
    FiltroDadosPessoais().filter(registro)
    assert registro.getMessage() == "email=[EMAIL]"


@pytest.mark.parametrize(
    ("entrada", "proibido"),
    [
        ("postgresql://agente:S3nhaForte@127.0.0.1:5432/vagas", "S3nhaForte"),
        ("CHAVE_CRIPTOGRAFIA=abc123segredo==", "abc123segredo"),
        ("senha: hunter2", "hunter2"),
        ("Authorization: Bearer abcdefghijklmnopqrstuvwxyz", "abcdefghijklmnop"),
    ],
)
def test_mascara_segredos(entrada: str, proibido: str) -> None:
    assert proibido not in mascarar(entrada)


def test_traceback_tambem_e_mascarado(caplog: pytest.LogCaptureFixture) -> None:
    """Ataque: o dado pessoal vai parar na mensagem de uma exceção, não no log em si."""
    from agente_vagas.seguranca.logs import FormatadorSeguro

    try:
        raise ValueError("falhou ao processar maria.silva@exemplo.com")
    except ValueError:
        import sys

        registro = logging.LogRecord("t", logging.ERROR, "", 0, "erro", None, sys.exc_info())
    linha = FormatadorSeguro("%(message)s").format(registro)
    assert "maria.silva" not in linha
    assert "[EMAIL]" in linha


def test_texto_gigante_nao_trava() -> None:
    import time

    inicio = time.perf_counter()
    mascarar("a" * 2_000_000)
    assert time.perf_counter() - inicio < 2


def test_bibliotecas_http_nao_registram_enderecos() -> None:
    from agente_vagas.seguranca.logs import configurar_logs

    configurar_logs()
    assert not logging.getLogger("httpx").isEnabledFor(logging.INFO)
