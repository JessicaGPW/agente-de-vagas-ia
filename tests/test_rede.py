import httpx
import pytest

from agente_vagas.config import RAIZ_PROJETO
from agente_vagas.seguranca.rede import (
    DominioNaoPermitido,
    RespostaGrandeDemais,
    carregar_dominios,
    cliente_restrito,
    enviar_json,
)

ARQUIVO = RAIZ_PROJETO / "config" / "dominios_permitidos.toml"


def _cliente_falso(permitidos: frozenset[str]) -> httpx.Client:
    falso = httpx.MockTransport(lambda req: httpx.Response(200, text="ok"))
    return cliente_restrito(permitidos, transporte=falso)


def test_dominio_permitido_passa() -> None:
    with _cliente_falso(frozenset({"radix.inhire.app"})) as c:
        assert c.get("https://radix.inhire.app/vagas").status_code == 200


def test_dominio_fora_da_lista_bloqueado() -> None:
    with _cliente_falso(frozenset({"radix.inhire.app"})) as c, pytest.raises(DominioNaoPermitido):
        c.get("https://site-malicioso.com/roubar")


def test_http_sem_s_bloqueado() -> None:
    with _cliente_falso(frozenset({"radix.inhire.app"})) as c, pytest.raises(DominioNaoPermitido):
        c.get("http://radix.inhire.app/vagas")


def test_redirecionamento_para_fora_bloqueado() -> None:
    def transporte(req: httpx.Request) -> httpx.Response:
        if req.url.host == "radix.inhire.app":
            return httpx.Response(302, headers={"Location": "https://evil.example/x"})
        return httpx.Response(200)

    cliente = cliente_restrito(
        frozenset({"radix.inhire.app"}), transporte=httpx.MockTransport(transporte)
    )
    with cliente, pytest.raises(DominioNaoPermitido):
        cliente.get("https://radix.inhire.app/vagas")


def test_analista_ats_nao_acessa_sites_de_vagas() -> None:
    assert "radix.inhire.app" not in carregar_dominios(ARQUIVO, "analista_ats")


def test_candidator_desligado() -> None:
    assert carregar_dominios(ARQUIVO, "candidator") == frozenset()


def test_agente_desconhecido() -> None:
    with pytest.raises(KeyError):
        carregar_dominios(ARQUIVO, "agente_inexistente")


def test_coletor_so_acessa_api_da_inhire() -> None:
    assert carregar_dominios(ARQUIVO, "coletor") == frozenset({"api.inhire.app"})


def test_porta_diferente_bloqueada() -> None:
    with _cliente_falso(frozenset({"radix.inhire.app"})) as c, pytest.raises(DominioNaoPermitido):
        c.get("https://radix.inhire.app:8443/vagas")


def test_nao_usa_proxy_nem_netrc_do_ambiente() -> None:
    assert cliente_restrito(frozenset()).trust_env is False


@pytest.mark.parametrize(
    "url",
    [
        "https://radix.inhire.app.evil.example/x",  # domínio parecido
        "https://evil.example#@radix.inhire.app/",  # truque com @ e #
        "https://169.254.169.254/latest/meta-data",  # endereço interno da nuvem
        "https://127.0.0.1/admin",  # o próprio computador
        "file:///C:/Users/maria/.env",  # arquivo local
    ],
)
def test_truques_de_url_bloqueados(url: str) -> None:
    with (
        _cliente_falso(frozenset({"radix.inhire.app"})) as c,
        pytest.raises((DominioNaoPermitido, httpx.UnsupportedProtocol)),
    ):
        c.get(url)


def test_resposta_gigante_interrompida() -> None:
    from agente_vagas.seguranca.rede import RespostaGrandeDemais, obter_json

    falso = httpx.MockTransport(lambda req: httpx.Response(200, content=b"[" + b"1," * 10_000))
    with (
        cliente_restrito(frozenset({"api.inhire.app"}), transporte=falso) as c,
        pytest.raises(RespostaGrandeDemais),
    ):
        obter_json(c, "https://api.inhire.app/x", limite=1000)


def test_analista_ats_so_fala_com_provedores_de_ia() -> None:
    assert carregar_dominios(ARQUIVO, "analista_ats") == {"api.anthropic.com", "openrouter.ai"}


def test_envio_para_de_baixar_resposta_grande_demais() -> None:
    gigante = httpx.MockTransport(lambda req: httpx.Response(200, text="x" * 5000))
    cliente = cliente_restrito(frozenset({"openrouter.ai"}), transporte=gigante)
    with pytest.raises(RespostaGrandeDemais):
        enviar_json(cliente, "https://openrouter.ai/api", {"a": 1}, limite=1000)
