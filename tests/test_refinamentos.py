from pathlib import Path

import pytest

from agente_vagas.cli import main
from agente_vagas.config import obter_configuracao
from agente_vagas.dominio.vaga import Vaga
from agente_vagas.filtros import Criterios, Senioridade
from agente_vagas.refinamentos import Refinamentos, Status, TipoFiltro, sugerir_por_cargo

TIPO = TipoFiltro.EXCLUIR_TERMO_TITULO
SEM_SENIOR = Criterios(
    senioridades_aceitas=frozenset(
        {Senioridade.JUNIOR, Senioridade.PLENO, Senioridade.NAO_INFORMADO}
    )
)


def _vaga(titulo: str) -> Vaga:
    return Vaga(
        fonte="radix",
        id_externo=titulo,
        titulo=titulo,
        empresa="Radix",
        url="https://radix.inhire.app/vagas/1",
    )


def test_sugestao_comeca_pendente_e_nao_vale_ate_aprovar(tmp_path: Path) -> None:
    ref = Refinamentos(tmp_path / "r.json")
    ref.propor(TIPO, "Gerente", "motivo", [], "regras")
    assert ref.termos_aprovados() == ()
    assert ref.pendentes()[0].valor == "gerente"


def test_aprovar_ativa_o_filtro_e_persiste(tmp_path: Path) -> None:
    arquivo = tmp_path / "r.json"
    ref = Refinamentos(arquivo)
    s = ref.propor(TIPO, "gerente", "motivo", [], "regras")
    assert s is not None
    ref.decidir(s.id, aprovar=True)
    ref.salvar()
    assert Refinamentos(arquivo).termos_aprovados() == ("gerente",)


def test_recusada_nao_volta_a_ser_sugerida(tmp_path: Path) -> None:
    ref = Refinamentos(tmp_path / "r.json")
    s = ref.propor(TIPO, "arquitet", "motivo", [], "regras")
    assert s is not None
    ref.decidir(s.id, aprovar=False)
    assert ref.propor(TIPO, "arquitet", "motivo", [], "regras") is None
    assert ref.registro.sugestoes[0].status is Status.RECUSADA


def test_nao_decide_duas_vezes(tmp_path: Path) -> None:
    ref = Refinamentos(tmp_path / "r.json")
    s = ref.propor(TIPO, "sme", "motivo", [], "regras")
    assert s is not None
    ref.decidir(s.id, aprovar=True)
    with pytest.raises(ValueError):
        ref.decidir(s.id, aprovar=False)
    with pytest.raises(KeyError):
        ref.decidir(999, aprovar=True)


def test_sugere_familias_de_cargo_com_exemplos(tmp_path: Path) -> None:
    ref = Refinamentos(tmp_path / "r.json")
    vagas = [
        _vaga("Profissional Líder Técnico Fullstack (Python + React)"),
        _vaga("Profissional Tech Lead Full Stack (Python + React)"),
        _vaga("Profissional Desenvolvedor FullStack Pleno"),
    ]
    novas = sugerir_por_cargo(vagas, ref, SEM_SENIOR)
    valores = {s.valor for s in novas}
    assert valores == {"lider", "tech lead"}
    assert novas[0].exemplos
    assert "não aceita vagas sênior" in novas[0].motivo
    assert sugerir_por_cargo(vagas, ref, SEM_SENIOR) == []  # não repete


def test_sem_preferencia_de_nivel_nao_sugere(tmp_path: Path) -> None:
    """Quem não disse que recusa sênior não recebe sugestão: o agente não supõe (ADR-0025)."""
    ref = Refinamentos(tmp_path / "r.json")
    vagas = [_vaga("Profissional Líder Técnico Fullstack"), _vaga("Gerente de Dados")]
    assert sugerir_por_cargo(vagas, ref, Criterios()) == []
    assert ref.pendentes() == []


def test_cli_aprova_por_numero(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    arquivo = tmp_path / "r.json"
    monkeypatch.setenv("ARQUIVO_REFINAMENTOS", str(arquivo))
    obter_configuracao.cache_clear()
    ref = Refinamentos(arquivo)
    ref.propor(TIPO, "gerente", "gestão", ["Gerente de Projetos"], "regras")
    ref.salvar()

    assert main(["refinamentos"]) == 0
    assert "[1] Excluir vagas com 'gerente'" in capsys.readouterr().out
    assert main(["refinamentos", "aprovar", "1"]) == 0
    assert Refinamentos(arquivo).termos_aprovados() == ("gerente",)
    assert main(["refinamentos", "aprovar"]) == 1
