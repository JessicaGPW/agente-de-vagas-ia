from pathlib import Path

import pytest
from pydantic import ValidationError

from agente_vagas.config import Configuracao, ConfiguracaoPortao, chave_privada_no_env_principal


def test_valor_vazio_conta_como_nao_configurado(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("ANTHROPIC_API_KEY=\nNOTA_ALERTA=75\n", encoding="utf-8")
    cfg = Configuracao(_env_file=env)  # type: ignore[call-arg]
    assert cfg.anthropic_api_key is None
    assert cfg.nota_alerta == 75


def test_segredo_nao_aparece_ao_imprimir(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("ANTHROPIC_API_KEY=sk-ant-segredo-muito-secreto\n", encoding="utf-8")
    cfg = Configuracao(_env_file=env)  # type: ignore[call-arg]
    assert "segredo-muito-secreto" not in repr(cfg)
    assert "segredo-muito-secreto" not in str(cfg.model_dump())


def test_empresas_vem_do_arquivo_de_configuracao(tmp_path: Path) -> None:
    from agente_vagas.coleta import carregar_empresas

    arquivo = tmp_path / "empresas.toml"
    arquivo.write_text(
        '[[inhire]]\ntenant = "alfa"\nempresa = "Alfa"\n\n[[inhire]]\ntenant = "beta"\n',
        encoding="utf-8",
    )
    assert carregar_empresas(arquivo) == [
        {"tenant": "alfa", "empresa": "Alfa"},
        {"tenant": "beta", "empresa": ""},
    ]


def test_chave_privada_nao_entra_na_configuracao_dos_agentes(tmp_path: Path) -> None:
    """ADR-0021: mesmo que a chave esteja no .env, os agentes não a carregam."""
    env = tmp_path / ".env"
    env.write_text("CHAVE_AUTORIZACAO_PRIVADA=segredo-de-assinar\n", encoding="utf-8")
    cfg = Configuracao(_env_file=env)  # type: ignore[call-arg]
    assert not any("privada" in campo for campo in Configuracao.model_fields)
    assert "segredo-de-assinar" not in str(cfg.model_dump())


def test_portao_le_a_chave_so_do_proprio_arquivo(tmp_path: Path) -> None:
    portao = tmp_path / ".env.portao"
    portao.write_text("# comentário\nCHAVE_AUTORIZACAO_PRIVADA=abc\n", encoding="utf-8")
    cfg = ConfiguracaoPortao(_env_file=portao)  # type: ignore[call-arg]
    assert cfg.chave_autorizacao_privada is not None
    assert cfg.chave_autorizacao_privada.get_secret_value() == "abc"
    vazio = ConfiguracaoPortao(_env_file=tmp_path / "nao-existe.env")  # type: ignore[call-arg]
    assert vazio.chave_autorizacao_privada is None


def test_alerta_quando_a_chave_privada_ficou_no_env(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("\ufeffCHAVE_AUTORIZACAO_PRIVADA=abc\nOUTRA=1\n", encoding="utf-8")
    assert chave_privada_no_env_principal(env)
    env.write_text("CHAVE_AUTORIZACAO_PRIVADA=\nCHAVE_AUTORIZACAO_PUBLICA=xyz\n", encoding="utf-8")
    assert not chave_privada_no_env_principal(env)
    assert not chave_privada_no_env_principal(tmp_path / "nao-existe")


def test_validade_da_autorizacao_no_maximo_24_horas(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("VALIDADE_AUTORIZACAO_HORAS=72\n", encoding="utf-8")
    with pytest.raises(ValidationError):
        Configuracao(_env_file=env)  # type: ignore[call-arg]


def test_testes_nao_leem_o_env_real_do_projeto() -> None:
    """Com o .env real (Telegram, chaves de IA), testes da rotina mandavam
    mensagem de verdade e falhavam no computador de quem roda. O conftest desliga esses arquivos."""
    assert Configuracao.model_config.get("env_file") is None
    assert ConfiguracaoPortao.model_config.get("env_file") is None
