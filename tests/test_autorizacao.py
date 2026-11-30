import json
from datetime import UTC, datetime, timedelta

import pytest

from agente_vagas.seguranca.autorizacao import (
    PROPOSITO,
    Autorizacao,
    AutorizacaoInvalida,
    RegistroEmMemoria,
    _b64,
    _de_b64,
    emitir,
    gerar_par_de_chaves,
    impressao_do_pacote,
    validar_e_consumir,
)

PRIVADA, PUBLICA = gerar_par_de_chaves()
UM_DIA = timedelta(hours=24)
PACOTE = impressao_do_pacote({"cv.pdf": b"%PDF-cv da vaga 123", "respostas.json": b"{}"})


def test_autorizacao_valida_funciona_uma_vez() -> None:
    registro = RegistroEmMemoria()
    bilhete = emitir(PRIVADA, "candidatar", "radix:123", PACOTE, UM_DIA)
    aut = validar_e_consumir(PUBLICA, bilhete, "candidatar", "radix:123", PACOTE, registro)
    assert aut.vaga == "radix:123"
    with pytest.raises(AutorizacaoInvalida, match="já foi usada"):
        validar_e_consumir(PUBLICA, bilhete, "candidatar", "radix:123", PACOTE, registro)


def test_outra_vaga_rejeitada() -> None:
    bilhete = emitir(PRIVADA, "candidatar", "radix:123", PACOTE, UM_DIA)
    with pytest.raises(AutorizacaoInvalida, match="outra"):
        validar_e_consumir(PUBLICA, bilhete, "candidatar", "radix:999", PACOTE, RegistroEmMemoria())


def test_expirada_rejeitada() -> None:
    bilhete = emitir(PRIVADA, "candidatar", "radix:123", PACOTE, timedelta(seconds=-1))
    with pytest.raises(AutorizacaoInvalida, match="expirada"):
        validar_e_consumir(PUBLICA, bilhete, "candidatar", "radix:123", PACOTE, RegistroEmMemoria())


def test_assinatura_de_outra_chave_rejeitada() -> None:
    outra_privada, _ = gerar_par_de_chaves()
    bilhete = emitir(outra_privada, "candidatar", "radix:123", PACOTE, UM_DIA)
    with pytest.raises(AutorizacaoInvalida, match="Assinatura"):
        validar_e_consumir(PUBLICA, bilhete, "candidatar", "radix:123", PACOTE, RegistroEmMemoria())


@pytest.mark.parametrize("lixo", ["lixo", "a.b.c", "", "." * 5, "x" * 5000, "a.!!!"])
def test_formato_invalido(lixo: str) -> None:
    with pytest.raises(AutorizacaoInvalida):
        validar_e_consumir(PUBLICA, lixo, "candidatar", "radix:123", PACOTE, RegistroEmMemoria())


def test_chave_publica_nao_consegue_assinar() -> None:
    """Ataque: um agente que só tem a chave pública tenta usá-la para fabricar um bilhete."""
    bilhete = emitir(PUBLICA, "candidatar", "radix:123", PACOTE, UM_DIA)
    with pytest.raises(AutorizacaoInvalida, match="Assinatura"):
        validar_e_consumir(PUBLICA, bilhete, "candidatar", "radix:123", PACOTE, RegistroEmMemoria())


def test_carga_alterada_rejeitada() -> None:
    """Ataque: trocar a vaga dentro do bilhete mantendo a assinatura original."""
    carga, assinatura = emitir(PRIVADA, "candidatar", "radix:123", PACOTE, UM_DIA).split(".")
    corpo = json.loads(_de_b64(carga))
    corpo["vaga"] = "radix:999"
    falsa = _b64(json.dumps(corpo, separators=(",", ":")).encode())
    with pytest.raises(AutorizacaoInvalida, match="Assinatura"):
        validar_e_consumir(
            PUBLICA, f"{falsa}.{assinatura}", "candidatar", "radix:999", PACOTE, RegistroEmMemoria()
        )


def test_acao_fora_da_lista_nao_e_emitida() -> None:
    with pytest.raises(ValueError, match="não pode ser autorizada"):
        emitir(PRIVADA, "apagar_tudo", "radix:123", PACOTE, UM_DIA)


def test_validade_acima_do_maximo_nao_e_emitida() -> None:
    with pytest.raises(ValueError, match="24"):
        emitir(PRIVADA, "candidatar", "radix:123", PACOTE, timedelta(days=30))


def test_bilhete_com_conteudo_malformado_mas_assinado_falha_fechado() -> None:
    """Mesmo com assinatura correta, conteúdo estranho é recusado sem travar o programa."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    chave = Ed25519PrivateKey.from_private_bytes(_de_b64(PRIVADA))
    for corpo in (
        {"acao": "candidatar"},
        {"acao": 1, "vaga": 2, "exp": "2999-01-01T00:00:00+00:00", "nonce": 3},
        {
            "acao": "candidatar",
            "vaga": "v",
            "pacote": PACOTE,
            "iat": "2026-01-01T00:00:00+00:00",
            "exp": "2999-01-01T00:00:00",
            "nonce": "n",
        },
        {
            "acao": "candidatar",
            "vaga": "v",
            "pacote": "nao-e-hash",
            "iat": "2026-01-01T00:00:00+00:00",
            "exp": "2999-01-01T00:00:00+00:00",
            "nonce": "n",
        },
    ):
        carga = _b64(json.dumps(corpo).encode())
        assinatura = _b64(chave.sign(f"{PROPOSITO}.{carga}".encode()))
        with pytest.raises(AutorizacaoInvalida):
            validar_e_consumir(
                PUBLICA, f"{carga}.{assinatura}", "candidatar", "v", PACOTE, RegistroEmMemoria()
            )


def test_registro_em_memoria_e_atomico_sob_concorrencia() -> None:
    from concurrent.futures import ThreadPoolExecutor

    registro = RegistroEmMemoria()
    agora = datetime.now(UTC)
    aut = Autorizacao("candidatar", "v", PACOTE, agora, agora + UM_DIA, "mesmo")
    with ThreadPoolExecutor(max_workers=16) as pool:
        resultados = list(pool.map(lambda _: registro.consumir(aut), range(200)))
    assert resultados.count(True) == 1


def test_chave_publica_invalida_e_erro_de_configuracao() -> None:
    bilhete = emitir(PRIVADA, "candidatar", "radix:123", PACOTE, UM_DIA)
    with pytest.raises(ValueError, match="Chave pública"):
        validar_e_consumir("curta", bilhete, "candidatar", "radix:123", PACOTE, RegistroEmMemoria())


def test_reaproveitar_bilhete_mudando_a_escrita_da_assinatura_falha() -> None:
    """Ataque do ciclo 2: alterar só a "escrita" da assinatura para burlar o uso único."""
    registro = RegistroEmMemoria()
    bilhete = emitir(PRIVADA, "candidatar", "radix:123", PACOTE, UM_DIA)
    validar_e_consumir(PUBLICA, bilhete, "candidatar", "radix:123", PACOTE, registro)
    carga, assinatura = bilhete.split(".")
    for variante in (assinatura + "==", assinatura + "!", "*" + assinatura):
        with pytest.raises(AutorizacaoInvalida):
            validar_e_consumir(
                PUBLICA, f"{carga}.{variante}", "candidatar", "radix:123", PACOTE, registro
            )


def test_conteudo_trocado_depois_da_aprovacao_e_recusado() -> None:
    """Ataque/defeito: a pessoa usuária aprovou um CV, mas o que vai sair é outro (ADR-0021)."""
    registro = RegistroEmMemoria()
    bilhete = emitir(PRIVADA, "candidatar", "radix:123", PACOTE, UM_DIA)
    outro = impressao_do_pacote({"cv.pdf": b"%PDF-cv REGERADO", "respostas.json": b"{}"})
    with pytest.raises(AutorizacaoInvalida, match="conteúdo mudou"):
        validar_e_consumir(PUBLICA, bilhete, "candidatar", "radix:123", outro, registro)
    # A recusa não gasta o bilhete: com o pacote certo ele ainda vale uma vez.
    validar_e_consumir(PUBLICA, bilhete, "candidatar", "radix:123", PACOTE, registro)


def test_impressao_muda_com_qualquer_byte_e_com_o_nome_das_partes() -> None:
    base = impressao_do_pacote({"cv.pdf": b"abc", "indicacao": b"sim"})
    assert base == impressao_do_pacote({"indicacao": b"sim", "cv.pdf": b"abc"})  # ordem não importa
    assert base != impressao_do_pacote({"cv.pdf": b"abd", "indicacao": b"sim"})
    assert base != impressao_do_pacote({"cv.pdf": b"abc", "indicacao": b"nao"})
    assert base != impressao_do_pacote({"cv.pdf": b"abc"})  # parte removida
    # Mover bytes de uma parte para outra também muda a impressão.
    assert impressao_do_pacote({"a": b"xy", "b": b""}) != impressao_do_pacote(
        {"a": b"x", "b": b"y"}
    )
    with pytest.raises(ValueError):
        impressao_do_pacote({})


def test_impressao_invalida_nao_e_emitida() -> None:
    with pytest.raises(ValueError, match="Impressão"):
        emitir(PRIVADA, "candidatar", "radix:123", "qualquer coisa", UM_DIA)


def test_bilhete_da_versao_antiga_nao_vale() -> None:
    """Bilhetes v1 (sem pacote) foram assinados com outro propósito e são recusados."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    chave = Ed25519PrivateKey.from_private_bytes(_de_b64(PRIVADA))
    corpo = {"acao": "candidatar", "vaga": "v", "exp": "2999-01-01T00:00:00+00:00", "nonce": "n"}
    carga = _b64(json.dumps(corpo).encode())
    assinatura = _b64(chave.sign(f"agente-vagas/autorizacao/v1.{carga}".encode()))
    with pytest.raises(AutorizacaoInvalida, match="Assinatura"):
        validar_e_consumir(
            PUBLICA, f"{carga}.{assinatura}", "candidatar", "v", PACOTE, RegistroEmMemoria()
        )


def test_validade_maxima_e_24_horas_como_nas_regras() -> None:
    from agente_vagas.seguranca.autorizacao import VALIDADE_MAXIMA

    assert timedelta(hours=24) == VALIDADE_MAXIMA
    emitir(PRIVADA, "candidatar", "radix:123", PACOTE, timedelta(hours=24))
    with pytest.raises(ValueError, match="24"):
        emitir(PRIVADA, "candidatar", "radix:123", PACOTE, timedelta(hours=25))
