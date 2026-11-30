import pytest

from agente_vagas.seguranca.cripto import Cofre, ErroCriptografia, gerar_chave


def test_cifra_e_decifra() -> None:
    cofre = Cofre([gerar_chave()])
    cifrado = cofre.cifrar("Maria, Recife")
    assert "Maria" not in cifrado
    assert cofre.decifrar(cifrado) == "Maria, Recife"


def test_chave_errada_falha() -> None:
    cifrado = Cofre([gerar_chave()]).cifrar("segredo")
    with pytest.raises(ErroCriptografia):
        Cofre([gerar_chave()]).decifrar(cifrado)


def test_dado_adulterado_falha() -> None:
    cofre = Cofre([gerar_chave()])
    cifrado = cofre.cifrar("segredo")
    adulterado = cifrado[:-2] + ("A" if cifrado[-2] != "A" else "B") + cifrado[-1]
    with pytest.raises(ErroCriptografia):
        cofre.decifrar(adulterado)


def test_rotacao_de_chave() -> None:
    antiga, nova = gerar_chave(), gerar_chave()
    cifrado = Cofre([antiga]).cifrar("perfil")
    cofre_novo = Cofre([nova, antiga])
    recifrado = cofre_novo.recifrar(cifrado)
    assert Cofre([nova]).decifrar(recifrado) == "perfil"


def test_exige_chave() -> None:
    with pytest.raises(ValueError):
        Cofre([])
