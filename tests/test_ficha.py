from datetime import date

import pytest

from tombo.abnt import Autor, Referencia
from tombo.bot.cartao import _arquivo, _ficha
from tombo.edicao import eh_instituicao
from tombo.edicao import le_data as _le_data


@pytest.mark.parametrize("valor,esperado", [
    ("05/03/2024", (date(2024, 3, 5), "dia")), ("3/2024", (date(2024, 3, 1), "mes")),
    ("2024", (date(2024, 1, 1), "ano")), ("", (None, "ano")),
])
def test_le_data(valor, esperado):
    assert _le_data(valor) == esperado


def test_data_invalida():
    with pytest.raises(ValueError):
        _le_data("ontem")


def test_instituicao_ou_pessoa():
    assert eh_instituicao("IBGE") and eh_instituicao("Ministério da Saúde")
    assert not eh_instituicao("Maria da Silva")


def test_ficha_avisa_o_que_falta_e_cabe_no_discord():
    ref = Referencia(url="https://x.org", titulo="Página", veiculo="x.org", acesso=date.today())
    e = _ficha(ref)
    assert "autor" in e.fields[-1].value and "data de publicação" in e.fields[-1].value
    assert len(e) <= 6000
    arquivo = _arquivo(Referencia(titulo="Á", autores=[Autor("Souza Lima", "Ana")]))
    assert arquivo.filename == "referencia-souza-lima.rtf"
