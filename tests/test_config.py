from pathlib import Path

from agente_vagas.config import Configuracao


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
