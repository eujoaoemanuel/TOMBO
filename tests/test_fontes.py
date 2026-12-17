"""Cada tipo de entrada vai para a fonte certa e sai como a NBR 6023 pede.

A rede é falsa (fixture ``web``): as respostas têm o formato real de cada API.
"""

import json
from datetime import date

import pytest
from conftest import FIX, Resp

from tombo import ia
from tombo.abnt import Referencia, texto
from tombo.extrair import FonteIlegivel, extrair
from tombo.fontes.livro import achar_isbn


def js(nome):
    return Resp(js=json.loads((FIX / nome).read_text(encoding="utf-8")))


# ──────────────────────────────────────────────────────────────── DOI fora do Crossref

def test_doi_do_datacite_vem_pelo_doi_org(web):
    web["api.crossref.org"] = Resp(status=404)
    web["doi.org/10.5281"] = js("datacite_csl.json")
    ref = extrair("10.5281/zenodo.1234567")
    assert ref.fonte == "DataCite"
    assert [a.abnt() for a in ref.autores] == ["LEÃO, João Emanuel", "GRUPO DE VIGILÂNCIA"]
    assert ref.data == date(2025, 6, 1) and ref.precisao == "mes"
    assert "DOI: https://doi.org/10.5281/zenodo.1234567." in texto(ref)


# ──────────────────────────────────────────────────────────────── ISBN

@pytest.mark.parametrize("entrada,isbn", [
    ("978-85-7541-600-6", "9788575416006"), ("ISBN 978 85 7541 600 6", "9788575416006"),
    ("85-359-0277-5", "8535902775"), ("978-85-7541-600-1", None),        # dígito verificador errado
    ("https://site.com/9788575416006", None),
])
def test_acha_isbn_so_com_digito_verificador_certo(entrada, isbn):
    assert achar_isbn(entrada) == isbn


def test_isbn_vira_livro_sem_url(web):
    web["openlibrary.org"] = js("openlibrary.json")
    ref = extrair("978-85-7541-600-6")
    assert texto(ref) == ("MENDES, Carlos Eduardo. Epidemiologia aplicada: métodos e práticas. "
                          "Rio de Janeiro: Editora Fiocruz, 2019.")


def test_isbn_desconhecido(web):
    with pytest.raises(FonteIlegivel, match="Open Library nem no Google Books"):
        extrair("978-85-7541-600-6")


# ──────────────────────────────────────────────────────────────── vídeo e verbete

def test_youtube_entra_pelo_titulo_com_duracao_e_canal(web):
    web["youtube.com/oembed"] = js("youtube_oembed.json")
    web["youtube.com/watch"] = Resp((FIX / "youtube_watch.html").read_bytes())
    ref = extrair("https://www.youtube.com/watch?v=abc123")
    assert ref.tipo == "video"
    assert texto(ref).startswith(
        "COMO funciona a escala de intensidade sísmica. [S. l.: s. n.], 2023. 1 vídeo (12 min). "
        "Publicado pelo canal Canal Ciência Todo Dia. Disponível em: https://www.youtube.com/watch?v=abc123.")


def test_wikipedia_vira_verbete_com_data_da_versao(web):
    web["pt.wikipedia.org/api"] = js("wikipedia.json")
    ref = extrair("https://pt.m.wikipedia.org/wiki/Norma_t%C3%A9cnica")
    assert texto(ref).startswith(
        "NORMA técnica. In: WIKIPÉDIA: a enciclopédia livre. [San Francisco, CA: Wikimedia Foundation], "
        "2 nov. 2025. Disponível em: https://pt.wikipedia.org/wiki/Norma_t%C3%A9cnica.")
    assert ("WIKIPÉDIA", True) in __import__("tombo.abnt", fromlist=["trechos"]).trechos(ref)


# ──────────────────────────────────────────────────────────────── PDF

def test_pdf_com_doi_na_primeira_pagina_vai_ao_crossref(web):
    web["api.crossref.org"] = js("crossref_artigo.json")
    web["revista.org"] = Resp((FIX / "artigo_com_doi.pdf").read_bytes(), ctype="application/pdf")
    ref = extrair("https://revista.org/download/artigo.pdf")
    assert ref.fonte == "Crossref" and ref.url == "https://revista.org/download/artigo.pdf"


def test_pdf_sem_doi_usa_metadados_do_arquivo(web):
    web["saude.pe.gov.br"] = Resp((FIX / "relatorio_sem_doi.pdf").read_bytes(), ctype="application/pdf")
    ref = extrair("https://saude.pe.gov.br/boletim.pdf")
    assert ref.fonte == "PDF" and ref.titulo == "Boletim epidemiológico de arboviroses 2023"


# ──────────────────────────────────────────────────────────────── páginas

def test_repositorio_de_teses_vira_trabalho_academico(web):
    web["repositorio"] = Resp((FIX / "repositorio_dissertacao.html").read_bytes())
    ref = extrair("https://repositorio.cesar.school/handle/123")
    assert ref.tipo == "academico"
    assert texto(ref).startswith(
        "LEÃO, João Emanuel dos Santos. Risco composto de arboviroses em Pernambuco. 2026. "
        "Dissertação (Mestrado) – CESAR School, 2026. Disponível em:")


def test_assinatura_e_time_sem_metadados(web):
    web["diariodecampo"] = Resp((FIX / "blog_sem_metadados.html").read_bytes())
    ref = extrair("https://diariodecampo.blog/terremotos")
    assert [a.abnt() for a in ref.autores] == ["MOURA, Ana Beatriz"]
    assert ref.data == date(2024, 9, 18)
    assert ref.titulo == "Por que a terra treme no Japão"


# ──────────────────────────────────────────────────────────────── título solto

def test_titulo_identico_acha_o_artigo(web):
    web["api.crossref.org/works?"] = js("crossref_busca.json")
    ref = extrair("Indicador composto de risco para arboviroses em municípios de pequeno porte")
    assert ref.doi == "10.1590/0102-311x00099999"


def test_titulo_parecido_nao_basta(web):
    web["api.crossref.org/works?"] = js("crossref_busca.json")
    with pytest.raises(FonteIlegivel, match="título exato"):
        extrair("Indicadores de risco em cidades grandes do Nordeste")


# ──────────────────────────────────────────────────────────────── IA local

def _sem_dados():
    return Referencia(url="https://jornal.com.br/x", veiculo="jornal.com.br", acesso=date.today())


TEXTO = ("Jornal do Agreste Feira de ciências reúne 40 escolas em Caruaru "
         "Publicado em 5 de março de 2024 por Carla Nunes Estudantes de 40 escolas…")


def test_ia_so_aceita_o_que_esta_escrito_na_pagina():
    resposta = {"titulo": "Feira de ciências reúne 40 escolas em Caruaru",
                "autores": ["Carla Nunes", "Roberto Inventado"], "veiculo": "Jornal do Agreste",
                "data": "5 de março de 2024"}
    ref = ia.completar(_sem_dados(), TEXTO, perguntar_ia=lambda _t: resposta)
    assert ref.titulo == "Feira de ciências reúne 40 escolas em Caruaru"
    assert [a.abnt() for a in ref.autores] == ["NUNES, Carla"]           # o inventado ficou de fora
    assert ref.data == date(2024, 3, 5) and ref.veiculo == "Jornal do Agreste"
    assert ref.fonte.endswith("IA local")


def test_ia_que_parafraseia_e_ignorada():
    resposta = {"titulo": "Feira de Ciências em Caruaru reúne escolas", "autores": [], "data": "2024-03-05"}
    ref = ia.completar(_sem_dados(), TEXTO, perguntar_ia=lambda _t: resposta)
    assert ref.titulo is None and ref.data is None and ref.fonte == "página"


def test_ia_desligada_nao_chama_ninguem(monkeypatch):
    monkeypatch.setattr(ia.config, "IA_URL", "")
    assert ia.completar(_sem_dados(), TEXTO) == _sem_dados()


def test_ia_nao_mexe_no_que_a_pagina_ja_disse():
    ref = Referencia(url="https://x", titulo="Título da página", veiculo="Site", acesso=date.today())
    novo = ia.completar(ref, TEXTO, perguntar_ia=lambda _t: {"titulo": "Jornal do Agreste", "autores": [],
                                                            "data": ""})
    assert novo.titulo == "Título da página"


def test_pagina_sem_metadados_com_ia_ligada(web, monkeypatch):
    web["jornaldoagreste"] = Resp((FIX / "pagina_so_texto.html").read_bytes())
    monkeypatch.setattr(ia.config, "IA_URL", "http://127.0.0.1:8080")

    class Post:
        def __init__(self, *a, **kw):
            self.pedido = kw["json"]

        def raise_for_status(self):
            pass

        def json(self):
            conteudo = json.dumps({"titulo": "Feira de ciências reúne 40 escolas em Caruaru",
                                   "autores": ["Carla Nunes"], "veiculo": "Jornal do Agreste",
                                   "data": "5 de março de 2024"})
            return {"choices": [{"message": {"content": conteudo}}]}
    monkeypatch.setattr(ia.requests, "post", Post)
    ref = extrair("https://jornaldoagreste.com.br/feira")
    assert texto(ref).startswith("NUNES, Carla. Feira de ciências reúne 40 escolas em Caruaru. "
                                 "Jornal do Agreste, 5 mar. 2024.")
    assert extrair("https://jornaldoagreste.com.br/feira", usar_ia=False).autores == []
