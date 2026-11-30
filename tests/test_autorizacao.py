import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from agente_vagas.seguranca.autorizacao import (
    PROPOSITO,
    VALIDADE_MAXIMA,
    AutorizacaoInvalida,
    RegistroEmMemoria,
    _b64,
    _de_b64,
    emitir,
    gerar_par_de_chaves,
    hash_do_pacote,
    ler_chave_privada,
    validar_e_consumir,
)

PRIVADA, PUBLICA = gerar_par_de_chaves()
PACOTE = hash_do_pacote(b"%PDF cv aprovado", {"pretensao": "a combinar"})
UM_DIA = timedelta(hours=24)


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
        {"acao": 1, "vaga": 2, "pacote": PACOTE, "exp": "2999-01-01T00:00:00+00:00", "nonce": 3},
        {
            "acao": "candidatar",
            "vaga": "v",
            "pacote": PACOTE,
            "exp": "2999-01-01T00:00:00",
            "nonce": "n",
        },
        {
            "acao": "candidatar",
            "vaga": "v",
            "pacote": "x",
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
    expira = datetime.now(UTC) + UM_DIA
    with ThreadPoolExecutor(max_workers=16) as pool:
        resultados = list(pool.map(lambda _: registro.consumir("mesmo", expira), range(200)))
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


def test_cv_trocado_depois_da_aprovacao_e_recusado() -> None:
    """Ataque: aprovar um CV e enviar outro (ou outra resposta) com o mesmo bilhete."""
    bilhete = emitir(PRIVADA, "candidatar", "radix:123", PACOTE, UM_DIA)
    outro_cv = hash_do_pacote(b"%PDF cv com experiencia inventada", {"pretensao": "a combinar"})
    outra_resposta = hash_do_pacote(b"%PDF cv aprovado", {"pretensao": "R$ 1"})
    for pacote in (outro_cv, outra_resposta):
        with pytest.raises(AutorizacaoInvalida, match="mudaram"):
            validar_e_consumir(
                PUBLICA, bilhete, "candidatar", "radix:123", pacote, RegistroEmMemoria()
            )


def test_hash_do_pacote_nao_depende_da_ordem_das_respostas() -> None:
    a = hash_do_pacote(b"cv", {"p1": "sim", "p2": "nao"})
    b = hash_do_pacote(b"cv", {"p2": "nao", "p1": "sim"})
    assert a == b and len(a) == 64
    assert a != hash_do_pacote(b"cv", {"p1": "sim", "p2": "não"})


def test_pacote_invalido_nao_e_emitido() -> None:
    with pytest.raises(ValueError, match="pacote"):
        emitir(PRIVADA, "candidatar", "radix:123", "abc", UM_DIA)


def test_validade_maxima_e_24_horas_como_nas_regras() -> None:
    from agente_vagas.config import Configuracao

    assert timedelta(hours=24) == VALIDADE_MAXIMA
    emitir(PRIVADA, "candidatar", "radix:123", PACOTE, timedelta(hours=24))
    with pytest.raises(ValueError, match="24"):
        emitir(PRIVADA, "candidatar", "radix:123", PACOTE, timedelta(hours=25))
    with pytest.raises(ValueError):
        Configuracao(_env_file=None, validade_autorizacao_horas=48)  # type: ignore[call-arg]


def test_bilhete_assinado_com_validade_longa_e_recusado_na_conferencia() -> None:
    """Ataque: alguém com a chave privada assina um bilhete de 72 h direto, sem `emitir`."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    chave = Ed25519PrivateKey.from_private_bytes(_de_b64(PRIVADA))
    exp = (datetime.now(UTC) + timedelta(hours=72)).isoformat()
    corpo = {"acao": "candidatar", "vaga": "v", "pacote": PACOTE, "exp": exp, "nonce": "n"}
    carga = _b64(json.dumps(corpo).encode())
    assinatura = _b64(chave.sign(f"{PROPOSITO}.{carga}".encode()))
    with pytest.raises(AutorizacaoInvalida, match="máximo"):
        validar_e_consumir(
            PUBLICA, f"{carga}.{assinatura}", "candidatar", "v", PACOTE, RegistroEmMemoria()
        )


def test_chave_privada_nao_esta_na_configuracao_geral(tmp_path: Path) -> None:
    """ADR-0021: a configuração que todos os agentes leem não carrega a chave privada."""
    from agente_vagas.config import Configuracao

    env = tmp_path / ".env"
    env.write_text(f"CHAVE_AUTORIZACAO_PRIVADA={PRIVADA}\n", encoding="utf-8")
    cfg = Configuracao(_env_file=env)  # type: ignore[call-arg]
    assert "chave_autorizacao_privada" not in Configuracao.model_fields
    assert PRIVADA not in repr(cfg.model_dump())


def test_chave_privada_e_lida_do_arquivo_proprio(tmp_path: Path) -> None:
    arquivo = tmp_path / "chave-aprovacao.key"
    with pytest.raises(ValueError, match="não encontrada"):
        ler_chave_privada(arquivo)
    arquivo.write_text(PRIVADA + "\n", encoding="utf-8")
    bilhete = emitir(ler_chave_privada(arquivo), "candidatar", "radix:1", PACOTE, UM_DIA)
    validar_e_consumir(PUBLICA, bilhete, "candidatar", "radix:1", PACOTE, RegistroEmMemoria())
