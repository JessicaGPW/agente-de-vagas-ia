from pathlib import Path

import pytest

from agente_vagas.config import RAIZ_PROJETO
from agente_vagas.dominio.vaga import Modalidade, Vaga
from agente_vagas.filtros import (
    Criterios,
    Graduacao,
    classificar_graduacao,
    filtrar,
    maior_salario_informado,
    motivo_descarte,
)

# Preferências de exemplo de uma pessoa usuária. O config/criterios.toml do repositório
# vem sem filtro (ADR-0025), então os testes declaram as suas.
EXEMPLO: dict[str, object] = {
    "modalidades_aceitas": ["remoto"],
    "termos_excluidos_titulo": ["banco de talentos", "estagio", "estagiari", "vagas afirmativas"],
    "senioridades_aceitas": ["junior", "pleno", "nao_informado"],
    "exigir_graduacao": True,
}
CRITERIOS = Criterios.de_dados(EXEMPLO, pretensao_minima=7000)


def _vaga(titulo: str = "Desenvolvedor Full Stack", descricao: str = "", **extra: object) -> Vaga:
    dados: dict[str, object] = {
        "fonte": "radix",
        "id_externo": titulo,
        "titulo": titulo,
        "empresa": "Radix",
        "modalidade": Modalidade.REMOTO,
        "descricao": descricao,
        "url": "https://radix.inhire.app/vagas/1",
    }
    dados.update(extra)
    return Vaga.model_validate(dados)


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("Superior completo em Ciência da Computação", Graduacao.EXIGE),
        ("Formação superior em Engenharia, prioritariamente elétrica.", Graduacao.EXIGE),
        ("Estar cursando Ciência de Dados ou áreas correlatas.", Graduacao.EXIGE),
        ("Requisito: ensino médio completo", Graduacao.NAO_EXIGE),
        ("Programa Jovem Aprendiz", Graduacao.NAO_EXIGE),
        ("Não é necessário ter formação na área", Graduacao.NAO_EXIGE),
        ("Experiência com Python e React", Graduacao.INDEFINIDO),
    ],
)
def test_classificar_graduacao(texto: str, esperado: Graduacao) -> None:
    assert classificar_graduacao(texto) is esperado


def test_salario() -> None:
    assert maior_salario_informado("Faixa de R$ 5.000 a R$ 8.500,00") == 8500
    assert maior_salario_informado("Salário compatível com o mercado") is None


def test_vaga_boa_passa() -> None:
    assert motivo_descarte(_vaga(descricao="Superior completo em Computação"), CRITERIOS) is None


def test_banco_de_talentos_descartado() -> None:
    vaga = _vaga("#VemPraRadix - Banco de Talentos (Tecnologia)")
    assert motivo_descarte(vaga, CRITERIOS) == "título contém 'banco de talentos'"


def test_nao_remota_descartada() -> None:
    assert motivo_descarte(_vaga(modalidade=Modalidade.HIBRIDO), CRITERIOS) == "modalidade hibrido"


def test_sem_graduacao_descartada() -> None:
    vaga = _vaga(descricao="Requisito: ensino médio completo")
    assert motivo_descarte(vaga, CRITERIOS) == "não exige graduação"


def test_graduacao_nao_mencionada_passa_para_analise() -> None:
    assert motivo_descarte(_vaga(descricao="Experiência com Python"), CRITERIOS) is None


def test_salario_abaixo_descarta_e_ausente_nao() -> None:
    abaixo = _vaga(descricao="Superior completo. Salário: R$ 4.000")
    sem_info = _vaga(descricao="Superior completo. Salário a combinar")
    assert motivo_descarte(abaixo, CRITERIOS) == "salário informado abaixo da pretensão"
    assert motivo_descarte(sem_info, CRITERIOS) is None


def test_filtrar_separa_aprovadas_e_descartadas() -> None:
    r = filtrar([_vaga("Dev"), _vaga("Banco de Talentos")], CRITERIOS)
    assert [v.titulo for v in r.aprovadas] == ["Dev"]
    assert len(r.descartadas) == 1


def test_pretensao_nao_fica_no_repositorio() -> None:
    texto = (RAIZ_PROJETO / "config" / "criterios.toml").read_text("utf-8")
    assert "7000" not in texto


@pytest.mark.parametrize(
    "titulo",
    [
        "Programa de Estágio Radix | Geração Desafio",
        "Estágio de Dados (Comunicação)",
        "Profissional Estagiário em Automação Industrial",
        "Vagas Afirmativas  | Pessoas com Deficiência (PCD)",
        "#VemPraRadix - Vagas de Estágio | AFIRMATIVAS PCD",
    ],
)
def test_estagios_e_vagas_afirmativas_descartados(titulo: str) -> None:
    assert motivo_descarte(_vaga(titulo), CRITERIOS) is not None


def test_vaga_profissional_nao_e_confundida_com_estagio() -> None:
    vaga = _vaga("Profissional Desenvolvedor Full Stack Pleno", "Superior completo")
    assert motivo_descarte(vaga, CRITERIOS) is None


@pytest.mark.parametrize(
    ("titulo", "passa"),
    [
        ("Profissional Desenvolvedor Full Stack Sênior", False),
        ("Profissional Business Analyst Sr.", False),
        ("Senior Industrial Automation SME", False),
        ("Profissional Desenvolvedor Full Stack Pleno/Sênior", True),
        ("Profissional Engenheiro de dados Pleno/Sr.", True),
        ("Profissional Desenvolvedor FullStack Pleno", True),
        ("Profissional Business Analyst", True),
    ],
)
def test_senioridade(titulo: str, passa: bool) -> None:
    motivo = motivo_descarte(_vaga(titulo, "Superior completo"), CRITERIOS)
    assert (motivo is None) is passa


def test_termos_aprovados_somam_aos_do_arquivo(tmp_path: Path) -> None:
    arquivo = tmp_path / "criterios.toml"
    arquivo.write_text('termos_excluidos_titulo = ["banco de talentos"]\n', "utf-8")
    crit = Criterios.carregar(arquivo, None, termos_aprovados=("lider",))
    vaga = _vaga("Profissional Líder Técnico Fullstack", "Superior completo")
    assert motivo_descarte(vaga, crit) == "título contém 'lider'"
    assert "banco de talentos" in crit.termos_excluidos_titulo


@pytest.mark.parametrize(
    "vaga",
    [
        _vaga("Profissional Analista de Dados Sênior"),
        _vaga("Estágio em Dados", modalidade=Modalidade.PRESENCIAL),
        _vaga("Gerente de Projetos", "Requisito: ensino médio completo"),
    ],
)
def test_criterios_do_repositorio_nao_filtram_nada(vaga: Vaga) -> None:
    """O arquivo publicado vem sem as preferências de ninguém: tudo passa (ADR-0025)."""
    crit = Criterios.carregar(RAIZ_PROJETO / "config" / "criterios.toml", None)
    assert motivo_descarte(vaga, crit) is None
    assert crit.aceita_senior


def test_sem_arquivo_de_criterios_tudo_passa(tmp_path: Path) -> None:
    crit = Criterios.carregar(tmp_path / "nao_existe.toml", None)
    assert motivo_descarte(_vaga("Coordenador Sênior", modalidade=Modalidade.HIBRIDO), crit) is None


def test_criterio_com_formato_errado_avisa(tmp_path: Path) -> None:
    arquivo = tmp_path / "criterios.toml"
    arquivo.write_text('modalidades_aceitas = "remoto"\n', "utf-8")
    with pytest.raises(ValueError, match="lista"):
        Criterios.carregar(arquivo, None)
