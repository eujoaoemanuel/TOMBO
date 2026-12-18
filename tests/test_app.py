"""O lado Python do app de mesa (sem abrir janela)."""

import json
from datetime import date

import pytest
from conftest import FIX, Resp

from tombo.abnt import Autor, Referencia, texto
from tombo.app import gaveta as mod_gaveta
from tombo.app import motor_ia


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setattr(mod_gaveta, "pasta_de_dados", lambda: tmp_path)
    monkeypatch.setattr(motor_ia, "pasta_de_dados", lambda: tmp_path)
    from tombo.app import janela
    return janela.Api()


def test_gaveta_guarda_em_ordem_alfabetica_e_sobrevive_a_reabrir(tmp_path):
    g = mod_gaveta.Gaveta(tmp_path / "g.json")
    g.guardar(Referencia(titulo="Zebra", autores=[Autor("Souza", "Ana")], data=date(2020, 1, 1)))
    g.guardar(Referencia(titulo="Ábaco", autores=[Autor("Álvares", "Rui")], url="https://x", acesso=date(2026, 1, 2)))
    de_novo = mod_gaveta.Gaveta(tmp_path / "g.json")
    assert [r.autores[0].sobrenome for _, r in de_novo.em_ordem()] == ["Álvares", "Souza"]
    assert de_novo.em_ordem()[0][1].acesso == date(2026, 1, 2)


def test_gaveta_corrompida_e_guardada_de_lado(tmp_path):
    (tmp_path / "g.json").write_text("{nada", encoding="utf-8")
    assert mod_gaveta.Gaveta(tmp_path / "g.json").fichas == {}
    assert (tmp_path / "g.json.corrompido").exists()


def test_api_monta_corrige_e_guarda(api, web):
    web["openlibrary.org"] = Resp(js=json.loads((FIX / "openlibrary.json").read_text(encoding="utf-8")))
    r = api.referencia("978-85-7541-600-6")
    assert r["ok"] and "<b>Epidemiologia aplicada</b>" in r["ficha"]["html"]
    corrigida = api.corrigir(r["ficha"]["ref"], {**r["ficha"]["campos"], "data": "2020"})
    assert corrigida["ficha"]["texto"].endswith("Editora Fiocruz, 2020.")
    assert api.guardar(corrigida["ficha"]["ref"])["gaveta"][0]["texto"] == corrigida["ficha"]["texto"]


def test_api_devolve_erro_legivel(api, web):
    r = api.referencia("isso não é nada")
    assert not r["ok"] and "link" in r["erro"]


def test_data_invalida_na_correcao(api):
    ref = mod_gaveta.para_dict(Referencia(titulo="X"))
    assert api.corrigir(ref, {"data": "ontem"})["ok"] is False


@pytest.mark.parametrize("plataforma,nomes,esperado", [
    ("win32", ["llama-b6000-bin-win-cuda-12.4-x64.zip", "llama-b6000-bin-win-cpu-x64.zip"],
     "llama-b6000-bin-win-cpu-x64.zip"),
    ("linux", ["llama-b6000-bin-ubuntu-vulkan-x64.tar.gz", "llama-b6000-bin-ubuntu-x64.tar.gz"],
     "llama-b6000-bin-ubuntu-x64.tar.gz"),
])
def test_escolhe_o_pacote_so_cpu(monkeypatch, plataforma, nomes, esperado):
    monkeypatch.setattr(motor_ia.sys, "platform", plataforma)
    assert motor_ia._asset_do_sistema([{"name": n} for n in nomes])["name"] == esperado


def test_rtf_da_gaveta_tem_negrito():
    from tombo.abnt import rtf
    ref = Referencia(titulo="Título", autores=[Autor("Silva", "Ana")], data=date(2020, 1, 1), tipo="livro")
    assert "{\\b T\\u237?tulo}" in rtf([ref]) and texto(ref).startswith("SILVA, Ana. Título.")


def test_api_so_expoe_metodos(api):
    """O pywebview percorre cada atributo público da API e entra nos que não são funções.
    Se a janela (ou a gaveta, ou o processo da IA) ficar pública, no Windows a interface trava."""
    publicos = {n: getattr(api, n) for n in dir(api) if not n.startswith("_")}
    assert publicos, "a página precisa de pelo menos um método"
    assert all(callable(v) for v in publicos.values()), [n for n, v in publicos.items() if not callable(v)]
