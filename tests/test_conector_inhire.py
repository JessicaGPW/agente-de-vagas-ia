"""Testes do conector InHire com respostas simuladas (sem acessar a internet)."""

import json

import httpx
import pytest

from agente_vagas.conectores.inhire import ConectorInHire, html_para_texto
from agente_vagas.dominio.vaga import Modalidade
from agente_vagas.seguranca.rede import DominioNaoPermitido, cliente_restrito

LISTA = {
    "tenantName": "Radix",
    "jobsPage": [
        {
            "jobId": "aaa-111",
            "displayName": "  Profissional AI Specialist ",
            "status": "published",
            "workplaceType": "Remote",
            "location": "BR",
        },
        {
            "jobId": "bbb-222",
            "displayName": "Analista de Dados",
            "status": "published",
            "workplaceType": "Hybrid",
            "location": "Rio de Janeiro",
        },
        {"jobId": "ccc-333", "displayName": "Vaga fechada", "status": "closed"},
    ],
}
DETALHE = {"description": "<p>Voc&ecirc; vai trabalhar com <b>Python</b>.</p><ul><li>RAG</li></ul>"}


def _montar(registro: list[httpx.Request]) -> ConectorInHire:
    def responder(req: httpx.Request) -> httpx.Response:
        registro.append(req)
        if req.url.path == "/job-posts/public/pages":
            return httpx.Response(200, text=json.dumps(LISTA))
        return httpx.Response(200, text=json.dumps(DETALHE))

    cliente = cliente_restrito(
        frozenset({"api.inhire.app"}), transporte=httpx.MockTransport(responder)
    )
    return ConectorInHire("radix", cliente, empresa="Radix", dormir=lambda _: None)


def test_converte_vagas_publicadas() -> None:
    registro: list[httpx.Request] = []
    vagas = _montar(registro).buscar_vagas()

    assert [v.titulo for v in vagas] == ["Profissional AI Specialist", "Analista de Dados"]
    assert vagas[0].modalidade is Modalidade.REMOTO
    assert vagas[1].modalidade is Modalidade.HIBRIDO
    assert str(vagas[0].url) == (
        "https://radix.inhire.app/vagas/aaa-111/profissional-ai-specialist"
    )
    assert "Você vai trabalhar com Python." in vagas[0].descricao
    assert "- RAG" in vagas[0].descricao


def test_envia_tenant_no_cabecalho() -> None:
    registro: list[httpx.Request] = []
    _montar(registro).buscar_vagas()
    assert all(r.headers["X-Tenant"] == "radix" for r in registro)


def test_nao_baixa_descricao_de_vaga_ja_vista() -> None:
    registro: list[httpx.Request] = []
    conector = _montar(registro)
    primeira = conector.buscar_vagas()
    registro.clear()

    conector.buscar_vagas(ja_vistas={v.chave_unica for v in primeira})

    assert [r.url.path for r in registro] == ["/job-posts/public/pages"]


def test_pausa_entre_requisicoes() -> None:
    pausas: list[float] = []
    cliente = cliente_restrito(
        frozenset({"api.inhire.app"}),
        transporte=httpx.MockTransport(
            lambda req: httpx.Response(
                200,
                text=json.dumps(LISTA if req.url.path.endswith("pages") else DETALHE),
            )
        ),
    )
    ConectorInHire("radix", cliente, pausa_segundos=1.0, dormir=pausas.append).buscar_vagas()
    assert pausas == [1.0, 1.0]


def test_rede_restrita_bloqueia_api_fora_da_lista() -> None:
    cliente = cliente_restrito(
        frozenset({"radix.inhire.app"}),
        transporte=httpx.MockTransport(lambda req: httpx.Response(200)),
    )
    with pytest.raises(DominioNaoPermitido):
        ConectorInHire("radix", cliente, dormir=lambda _: None).buscar_vagas()


def test_tenant_invalido() -> None:
    with pytest.raises(ValueError):
        ConectorInHire("radix/../x", httpx.Client())


def test_html_para_texto() -> None:
    assert html_para_texto("<h2>T&iacute;tulo</h2><p>a&nbsp;b</p>") == "Título\na b"


def _conector_com(lista: dict[str, object], detalhe: dict[str, object]) -> ConectorInHire:
    def responder(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/job-posts/public/pages":
            return httpx.Response(200, text=json.dumps(lista))
        return httpx.Response(200, text=json.dumps(detalhe))

    cliente = cliente_restrito(
        frozenset({"api.inhire.app"}), transporte=httpx.MockTransport(responder)
    )
    return ConectorInHire("radix", cliente, dormir=lambda _: None)


@pytest.mark.parametrize("id_malicioso", ["../../admin", "x/../../y", "a?b=1", "@evil.com", ""])
def test_identificador_malicioso_e_ignorado(id_malicioso: str) -> None:
    lista = {"jobsPage": [{"jobId": id_malicioso, "displayName": "X", "status": "published"}]}
    assert _conector_com(lista, {}).buscar_vagas() == []


def test_titulo_e_descricao_sao_limpos_e_cortados() -> None:
    lista = {
        "jobsPage": [
            {"jobId": "ok-1", "displayName": "Dev\x1b[2J" + "A" * 500, "status": "published"}
        ]
    }
    detalhe = {"description": "<p>Python&#27;[31m\u202e</p>"}
    (vaga,) = _conector_com(lista, detalhe).buscar_vagas()
    assert "\x1b" not in vaga.titulo and len(vaga.titulo) <= 300
    assert "\x1b" not in vaga.descricao and "\u202e" not in vaga.descricao


def test_resposta_em_formato_estranho_nao_quebra() -> None:
    assert _conector_com({"jobsPage": "nao-e-lista"}, {}).buscar_vagas() == []
    assert _conector_com({"jobsPage": [1, None, "x"]}, {}).buscar_vagas() == []
