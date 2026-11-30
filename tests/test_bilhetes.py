"""Registro de bilhetes no banco: uso único entre processos e auditoria (ADR-0021)."""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import text

from agente_vagas.banco.bilhetes import RegistroNoBanco
from agente_vagas.banco.conexao import atualizar_estrutura, criar_engine, fabrica_de_sessoes
from agente_vagas.seguranca.autorizacao import (
    AutorizacaoInvalida,
    emitir,
    gerar_par_de_chaves,
    impressao_do_pacote,
    validar_e_consumir,
)
from agente_vagas.seguranca.cripto import Cofre, gerar_chave

PRIVADA, PUBLICA = gerar_par_de_chaves()
PACOTE = impressao_do_pacote({"cv.pdf": b"%PDF-cv", "indicacao": b"nao"})
COFRE = Cofre([gerar_chave()])


@pytest.fixture(params=["sqlite", "postgres"])
def url(request: pytest.FixtureRequest, tmp_path: Path) -> str:
    if request.param == "sqlite":
        return f"sqlite:///{tmp_path / 'bilhetes.db'}"
    url = os.environ.get("TEST_DATABASE_URL", "")
    if not url:
        pytest.skip("TEST_DATABASE_URL não definido (PostgreSQL de teste só no CI)")
    return url


def _registro(url: str, limpar: bool = False) -> RegistroNoBanco:
    """Cada chamada abre uma conexão nova, como se fosse outro processo."""
    engine = criar_engine(url)
    if limpar:
        with engine.begin() as conexao:
            for tabela in ("vagas", "bilhetes_usados", "alembic_version"):
                conexao.execute(text(f"DROP TABLE IF EXISTS {tabela}"))
    atualizar_estrutura(engine)
    return RegistroNoBanco(fabrica_de_sessoes(engine), COFRE)


def test_bilhete_vale_uma_vez_mesmo_em_outro_processo(url: str) -> None:
    rotina, comando_manual = _registro(url, limpar=True), _registro(url)
    bilhete = emitir(PRIVADA, "candidatar", "radix:1", PACOTE, timedelta(hours=1))
    validar_e_consumir(PUBLICA, bilhete, "candidatar", "radix:1", PACOTE, rotina)
    with pytest.raises(AutorizacaoInvalida, match="já foi usada"):
        validar_e_consumir(PUBLICA, bilhete, "candidatar", "radix:1", PACOTE, comando_manual)


def test_uso_simultaneo_so_um_vence(url: str) -> None:
    registros = [_registro(url, limpar=True)] + [_registro(url) for _ in range(3)]
    bilhete = emitir(PRIVADA, "candidatar", "radix:2", PACOTE, timedelta(hours=1))

    def tentar(i: int) -> bool:
        try:
            validar_e_consumir(
                PUBLICA, bilhete, "candidatar", "radix:2", PACOTE, registros[i % len(registros)]
            )
        except AutorizacaoInvalida:
            return False
        return True

    with ThreadPoolExecutor(max_workers=8) as pool:
        resultados = list(pool.map(tentar, range(24)))
    assert resultados.count(True) == 1


def test_auditoria_guarda_o_que_foi_aprovado_cifrado(url: str) -> None:
    registro = _registro(url, limpar=True)
    bilhete = emitir(PRIVADA, "candidatar", "radix:3", PACOTE, timedelta(hours=1))
    aut = validar_e_consumir(PUBLICA, bilhete, "candidatar", "radix:3", PACOTE, registro)
    registro.registrar_resultado(aut.nonce, "enviado")

    [entrada] = registro.auditoria()
    assert (entrada.acao, entrada.vaga, entrada.pacote) == ("candidatar", "radix:3", PACOTE)
    assert entrada.resultado == "enviado"
    assert entrada.usado_em >= entrada.emitido_em.replace(tzinfo=entrada.usado_em.tzinfo)

    # No banco, a vaga e a impressão não aparecem em texto aberto (regra 2).
    with criar_engine(url).connect() as conexao:
        bruto = conexao.execute(text("SELECT detalhes FROM bilhetes_usados")).scalar_one()
    assert "radix:3" not in bruto and PACOTE not in bruto


def test_resultado_so_uma_vez_e_so_valores_conhecidos(url: str) -> None:
    registro = _registro(url, limpar=True)
    bilhete = emitir(PRIVADA, "candidatar", "radix:4", PACOTE, timedelta(hours=1))
    aut = validar_e_consumir(PUBLICA, bilhete, "candidatar", "radix:4", PACOTE, registro)
    with pytest.raises(ValueError):
        registro.registrar_resultado(aut.nonce, "talvez")
    registro.registrar_resultado(aut.nonce, "falhou")
    with pytest.raises(ValueError, match="já foi registrado"):
        registro.registrar_resultado(aut.nonce, "enviado")
    with pytest.raises(ValueError, match="não encontrado"):
        registro.registrar_resultado("nonce-inexistente", "enviado")


def test_recusa_por_conteudo_trocado_nao_gasta_o_bilhete(url: str) -> None:
    registro = _registro(url, limpar=True)
    bilhete = emitir(PRIVADA, "candidatar", "radix:5", PACOTE, timedelta(hours=1))
    outro = impressao_do_pacote({"cv.pdf": b"%PDF-outro", "indicacao": b"nao"})
    with pytest.raises(AutorizacaoInvalida, match="conteúdo mudou"):
        validar_e_consumir(PUBLICA, bilhete, "candidatar", "radix:5", outro, registro)
    assert registro.auditoria() == []
    # O bilhete continua válido com o pacote certo.
    validar_e_consumir(PUBLICA, bilhete, "candidatar", "radix:5", PACOTE, registro)
