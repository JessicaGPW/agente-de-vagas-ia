"""Testes do banco usando SQLite temporário (mesmo código, sem precisar do Docker)."""

import os
from collections.abc import Set
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import inspect, text

from agente_vagas.banco.conexao import (
    atualizar_estrutura,
    criar_engine,
    fabrica_de_sessoes,
    normalizar_url,
)
from agente_vagas.banco.modelos import Base
from agente_vagas.banco.repositorio import RegistroDeBilhetesNoBanco, RepositorioVagas
from agente_vagas.dominio.vaga import Modalidade, Vaga


def _vaga(id_: str, titulo: str = "Dev Python", descricao: str = "Superior completo") -> Vaga:
    return Vaga(
        fonte="radix",
        id_externo=id_,
        titulo=titulo,
        empresa="Radix",
        modalidade=Modalidade.REMOTO,
        descricao=descricao,
        url=f"https://radix.inhire.app/vagas/{id_}",
    )


@pytest.fixture(params=["sqlite", "postgres"])
def repo(request: pytest.FixtureRequest, tmp_path: Path) -> RepositorioVagas:
    """Roda cada teste no SQLite e, se TEST_DATABASE_URL existir (CI), também no PostgreSQL."""
    if request.param == "sqlite":
        url = f"sqlite:///{tmp_path / 'teste.db'}"
    else:
        url = os.environ.get("TEST_DATABASE_URL", "")
        if not url:
            pytest.skip("TEST_DATABASE_URL não definido (PostgreSQL de teste só no CI)")
    engine = criar_engine(url)
    with engine.begin() as conexao:  # começa do zero
        conexao.execute(text("DROP TABLE IF EXISTS vagas"))
        conexao.execute(text("DROP TABLE IF EXISTS bilhetes_usados"))
        conexao.execute(text("DROP TABLE IF EXISTS alembic_version"))
    atualizar_estrutura(engine)
    return RepositorioVagas(fabrica_de_sessoes(engine))


def test_normalizar_url() -> None:
    assert normalizar_url("postgresql://u:s@h/db") == "postgresql+psycopg://u:s@h/db"
    assert normalizar_url("postgres://u:s@h/db") == "postgresql+psycopg://u:s@h/db"
    assert normalizar_url("sqlite:///x.db") == "sqlite:///x.db"


def test_migracao_cria_as_mesmas_colunas_do_modelo(tmp_path: Path) -> None:
    engine = criar_engine(f"sqlite:///{tmp_path / 'm.db'}")
    atualizar_estrutura(engine)
    no_banco = {c["name"] for c in inspect(engine).get_columns("vagas")}
    no_modelo = set(Base.metadata.tables["vagas"].columns.keys())
    assert no_banco == no_modelo


def test_migracao_pode_rodar_duas_vezes(tmp_path: Path) -> None:
    engine = criar_engine(f"sqlite:///{tmp_path / 'm.db'}")
    atualizar_estrutura(engine)
    atualizar_estrutura(engine)


def test_primeira_coleta_grava_tudo_como_novo(repo: RepositorioVagas) -> None:
    a, b = _vaga("1"), _vaga("2", "Gerente")
    resumo = repo.registrar_coleta("radix", [a, b], {a.chave_unica: None, b.chave_unica: "x"})
    assert (resumo.novas, resumo.atualizadas, resumo.encerradas) == (2, 0, 0)
    assert [v.titulo for v in repo.aprovadas_ativas()] == ["Dev Python"]


def test_vaga_repetida_nao_duplica(repo: RepositorioVagas) -> None:
    a = _vaga("1")
    repo.registrar_coleta("radix", [a], {a.chave_unica: None})
    resumo = repo.registrar_coleta("radix", [a.model_copy(update={"descricao": ""})], {})
    assert (resumo.novas, resumo.atualizadas) == (0, 1)
    assert len(repo.aprovadas_ativas()) == 1
    # descrição vazia na segunda coleta não apaga a guardada
    assert repo.descricoes_conhecidas("radix")[a.chave_unica] == "Superior completo"


def test_vaga_que_saiu_do_site_vira_inativa(repo: RepositorioVagas) -> None:
    a, b = _vaga("1"), _vaga("2")
    agora = datetime.now(UTC)
    repo.registrar_coleta("radix", [a, b], {a.chave_unica: None, b.chave_unica: None}, agora)
    resumo = repo.registrar_coleta("radix", [a], {a.chave_unica: None}, agora + timedelta(days=1))
    assert resumo.encerradas == 1
    assert [v.id_externo for v in repo.aprovadas_ativas()] == ["1"]


def test_coleta_vazia_encerra_todas(repo: RepositorioVagas) -> None:
    a = _vaga("1")
    repo.registrar_coleta("radix", [a], {a.chave_unica: None})
    assert repo.registrar_coleta("radix", [], {}).encerradas == 1


def test_outra_fonte_nao_e_afetada(repo: RepositorioVagas) -> None:
    a = _vaga("1")
    repo.registrar_coleta("radix", [a], {a.chave_unica: None})
    repo.registrar_coleta("outra", [], {})
    assert len(repo.aprovadas_ativas()) == 1


class _ConectorFalso:
    nome = "radix"
    dominios: tuple[str, ...] = ()

    def __init__(self) -> None:
        self.ja_vistas_recebidas: Set[str] = frozenset()

    def buscar_vagas(self, ja_vistas: Set[str] = frozenset()) -> list[Vaga]:
        self.ja_vistas_recebidas = ja_vistas
        vaga = _vaga("1", "Profissional Desenvolvedor Full Stack Pleno")
        if vaga.chave_unica in ja_vistas:
            vaga = vaga.model_copy(update={"descricao": ""})
        return [vaga]


def test_coletar_grava_e_na_segunda_vez_reconhece(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from agente_vagas import cli, coleta
    from agente_vagas.config import obter_configuracao

    conector = _ConectorFalso()
    monkeypatch.setattr(coleta, "conectores_ativos", lambda: [conector])
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'c.db'}")
    monkeypatch.setenv("ARQUIVO_REFINAMENTOS", str(tmp_path / "r.json"))
    obter_configuracao.cache_clear()

    assert cli.main(["coletar"]) == 0
    assert "+ NOVA Profissional Desenvolvedor Full Stack Pleno" in capsys.readouterr().out

    assert cli.main(["coletar"]) == 0  # regra 2: uma coleta por dia por site
    assert "já foi coletada hoje" in capsys.readouterr().out

    assert cli.main(["coletar", "--forcar"]) == 0
    saida = capsys.readouterr().out
    assert "+ Profissional Desenvolvedor Full Stack Pleno" in saida  # passou de novo no filtro
    assert "0 novas, 1 já conhecidas" in saida
    assert conector.ja_vistas_recebidas  # não baixou a descrição de novo


def test_injecao_sql_em_texto_da_vaga_e_gravada_como_texto(repo: RepositorioVagas) -> None:
    """Ataque: título/descrição com comandos SQL. O banco grava como texto e nada acontece."""
    ataque = "x'); DROP TABLE vagas; --"
    a = _vaga("1' OR '1'='1", titulo=ataque, descricao=ataque)
    repo.registrar_coleta("radix", [a], {a.chave_unica: None})
    (gravada,) = repo.aprovadas_ativas()
    assert gravada.titulo == ataque
    assert repo.descricoes_conhecidas("radix' OR '1'='1") == {}


def _registro_de_bilhetes(repo: RepositorioVagas) -> RegistroDeBilhetesNoBanco:
    return RegistroDeBilhetesNoBanco(repo._sessoes)


def test_bilhete_usado_fica_gravado_mesmo_depois_de_reiniciar(repo: RepositorioVagas) -> None:
    """ADR-0021: o uso único sobrevive ao programa fechar (antes era só em memória)."""
    expira = datetime.now(UTC) + timedelta(hours=24)
    assert _registro_de_bilhetes(repo).consumir("nonce-1", expira) is True
    reiniciado = _registro_de_bilhetes(repo)  # objeto novo, mesmo banco
    assert reiniciado.consumir("nonce-1", expira) is False
    assert reiniciado.consumir("nonce-2", expira) is True


def test_bilhete_no_banco_e_atomico_sob_concorrencia(repo: RepositorioVagas) -> None:
    from concurrent.futures import ThreadPoolExecutor

    if repo._sessoes.kw["bind"].dialect.name == "sqlite":
        pytest.skip("SQLite não aceita escrita concorrente; o teste roda no PostgreSQL do CI")
    registro = _registro_de_bilhetes(repo)
    expira = datetime.now(UTC) + timedelta(hours=24)
    with ThreadPoolExecutor(max_workers=8) as pool:
        resultados = list(pool.map(lambda _: registro.consumir("mesmo", expira), range(40)))
    assert resultados.count(True) == 1


def test_validar_e_consumir_com_registro_no_banco(repo: RepositorioVagas) -> None:
    from agente_vagas.seguranca.autorizacao import (
        AutorizacaoInvalida,
        emitir,
        gerar_par_de_chaves,
        hash_do_pacote,
        validar_e_consumir,
    )

    privada, publica = gerar_par_de_chaves()
    pacote = hash_do_pacote(b"cv", {})
    bilhete = emitir(privada, "candidatar", "radix:1", pacote, timedelta(hours=1))
    validar_e_consumir(
        publica, bilhete, "candidatar", "radix:1", pacote, _registro_de_bilhetes(repo)
    )
    with pytest.raises(AutorizacaoInvalida, match="já foi usada"):
        validar_e_consumir(
            publica, bilhete, "candidatar", "radix:1", pacote, _registro_de_bilhetes(repo)
        )
