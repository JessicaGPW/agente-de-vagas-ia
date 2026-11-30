from agente_vagas.dominio.vaga import Modalidade, Vaga


def test_chave_unica_estavel() -> None:
    a = Vaga(
        fonte="radix",
        id_externo="1",
        titulo="Dev",
        empresa="Radix",
        url="https://radix.inhire.app/vagas/1",
    )
    b = a.model_copy(update={"titulo": "Dev Python"})
    assert a.chave_unica == b.chave_unica
    assert a.modalidade is Modalidade.NAO_INFORMADO
