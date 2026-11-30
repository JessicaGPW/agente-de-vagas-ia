"""Etapa 6: rotina diária e notificador do Telegram (tudo simulado, nada sai para a rede)."""

import json
from collections.abc import Set
from datetime import UTC, datetime
from pathlib import Path

import httpx
import httpx2
import pytest

from agente_vagas import cli, coleta, provedores_ia
from agente_vagas.dominio.vaga import Modalidade, Vaga
from agente_vagas.notificador import (
    ErroNotificacao,
    ResumoDia,
    Telegram,
    VagaNotificada,
    mensagem_alerta,
    mensagem_resumo,
)
from agente_vagas.perfil.armazenamento import salvar_perfil
from agente_vagas.perfil.modelo import Contato, Experiencia, PerfilMestre
from agente_vagas.provedores_ia import cliente_anthropic
from agente_vagas.seguranca.cripto import Cofre, gerar_chave
from agente_vagas.seguranca.rede import cliente_restrito

TOKEN = "123456789:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"


def _telegram(registro: list[httpx.Request], status: int = 200, corpo: object = None) -> Telegram:
    def responder(req: httpx.Request) -> httpx.Response:
        registro.append(req)
        return httpx.Response(status, text=json.dumps(corpo if corpo is not None else {"ok": True}))

    cliente = cliente_restrito(
        frozenset({"api.telegram.org"}), transporte=httpx.MockTransport(responder)
    )
    return Telegram(cliente, TOKEN, "4242")


def test_mensagem_vai_em_texto_puro_so_para_o_chat_configurado() -> None:
    registro: list[httpx.Request] = []
    _telegram(registro).enviar("Olá\x1b[2J *negrito* <b>x</b>")
    req = registro[0]
    corpo = json.loads(req.content)
    assert req.url.host == "api.telegram.org" and req.url.path.endswith("/sendMessage")
    assert corpo["chat_id"] == "4242"
    assert "parse_mode" not in corpo  # sem Markdown/HTML: a vaga não formata a mensagem
    assert corpo["text"] == "Olá[2J *negrito* <b>x</b>"  # sem caracteres de controle


@pytest.mark.parametrize(("status", "trecho"), [(401, "TOKEN"), (400, "CHAT_ID"), (500, "500")])
def test_erro_do_telegram_nunca_mostra_o_token(status: int, trecho: str) -> None:
    with pytest.raises(ErroNotificacao, match=trecho) as erro:
        _telegram([], status=status, corpo={"ok": False}).enviar("x")
    assert TOKEN not in str(erro.value)
    assert erro.value.__cause__ is None and erro.value.__suppress_context__


def test_resposta_estranha_vira_erro_generico_sem_token() -> None:
    with pytest.raises(ErroNotificacao) as erro:
        _telegram([], corpo={"ok": False}).enviar("x")
    assert TOKEN not in str(erro.value)


def test_descobrir_chat_lista_quem_falou_com_o_bot() -> None:
    corpo = {"ok": True, "result": [{"message": {"chat": {"id": 4242, "first_name": "J"}}}]}
    assert _telegram([], corpo=corpo).chats_recentes() == [("4242", "J")]


def test_alerta_leva_so_dados_publicos_da_vaga() -> None:
    texto = mensagem_alerta(
        VagaNotificada("c6f868f5", "Dev\x1b[2J IA", "Radix", 85, "https://radix.inhire.app/v/1")
    )
    assert "nota 85" in texto and "cv c6f868f5" in texto and "\x1b" not in texto
    resumo = mensagem_resumo(ResumoDia(3, 2, 1, 7, [], 0.0012, ["aviso"]), 50)
    assert "3 vaga(s) nova(s), 2 analisada(s), 1 suspeita(s)" in resumo
    assert "nota 50+): 7" in resumo and "US$ 0.0012" in resumo and "! aviso" in resumo


# --- rotina completa --------------------------------------------------------------


class _Conector:
    nome = "radix"
    dominios: tuple[str, ...] = ()

    def buscar_vagas(self, ja_vistas: Set[str] = frozenset()) -> list[Vaga]:
        return [
            Vaga(
                fonte="radix",
                id_externo="c6f868f5-aaaa",
                titulo="Desenvolvedora Python Pleno",
                empresa="Radix",
                modalidade=Modalidade.REMOTO,
                descricao="Python, RAG. Superior completo.",
                url="https://radix.inhire.app/vagas/c6f868f5-aaaa",
            )
        ]


def _anthropic(registro: list[httpx2.Request]):  # type: ignore[no-untyped-def]
    analise = {
        "nota": 88,
        "resumo": "Atende Python e RAG.",
        "pontos_fortes": ["Python"],
        "lacunas": [],
        "palavras_chave_ausentes": [],
    }

    def responder(req: httpx2.Request) -> httpx2.Response:
        registro.append(req)
        return httpx2.Response(
            200,
            json={
                "id": "m",
                "type": "message",
                "role": "assistant",
                "model": "claude-haiku-5-5",
                "content": [{"type": "text", "text": json.dumps(analise)}],
                "stop_reason": "end_turn",
                "stop_details": None,
                "usage": {"input_tokens": 1000, "output_tokens": 100},
            },
        )

    return lambda chave, permitidos, **_k: cliente_anthropic(
        chave, permitidos, transporte=httpx2.MockTransport(responder)
    )


def test_rotina_coleta_analisa_alerta_uma_vez_e_resume(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    chave = gerar_chave()
    perfil = PerfilMestre(
        importado_em=datetime.now(UTC),
        contato=Contato(nome="Maria Teste", emails=["maria@exemplo.com"]),
        experiencias=[Experiencia(empresa="Alfa", cargo="Dev", descricao="Python e RAG")],
    )
    salvar_perfil(perfil, tmp_path / "perfil.enc", Cofre([chave]))
    for nome, valor in {
        "CHAVE_CRIPTOGRAFIA": chave,
        "ANTHROPIC_API_KEY": "chave-de-teste",
        "DATABASE_URL": f"sqlite:///{tmp_path / 'r.db'}",
        "ARQUIVO_PERFIL": str(tmp_path / "perfil.enc"),
        "ARQUIVO_REFINAMENTOS": str(tmp_path / "ref.json"),
    }.items():
        monkeypatch.setenv(nome, valor)
    monkeypatch.setattr(coleta, "conectores_ativos", lambda: [_Conector()])
    ia: list[httpx2.Request] = []
    monkeypatch.setattr(provedores_ia, "cliente_anthropic", _anthropic(ia))
    enviados: list[httpx.Request] = []
    monkeypatch.setattr(cli, "_telegram", lambda: _telegram(enviados))

    assert cli.main(["rotina"]) == 0
    textos = [json.loads(r.content)["text"] for r in enviados]
    assert len(textos) == 2
    assert "Vaga muito boa: nota 88" in textos[0] and "cv c6f868f5" in textos[0]
    assert "1 vaga(s) nova(s), 1 analisada(s)" in textos[1]
    assert "88  [c6f868f5] Desenvolvedora Python Pleno" in textos[1]
    assert all("maria@exemplo.com" not in t and "Maria Teste" not in t for t in textos)

    # Segunda vez no mesmo dia: não coleta de novo, não analisa nem alerta de novo.
    enviados.clear()
    assert cli.main(["rotina"]) == 0
    textos = [json.loads(r.content)["text"] for r in enviados]
    assert len(textos) == 1 and textos[0].startswith("Resumo do dia")
    assert "já foi coletada hoje" in capsys.readouterr().out
    assert len(ia) == 1


def test_rotina_sem_telegram_mostra_o_resumo_no_terminal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 's.db'}")
    monkeypatch.setenv("ARQUIVO_REFINAMENTOS", str(tmp_path / "ref.json"))
    monkeypatch.setattr(coleta, "conectores_ativos", lambda: [])
    assert cli.main(["rotina"]) == 0
    saida = capsys.readouterr().out
    assert "Resumo do dia" in saida and "Telegram não configurado" in saida
