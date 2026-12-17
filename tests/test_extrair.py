import json
from datetime import date

import pytest
from conftest import FIX, Resp

from tombo import extrair as metadata
from tombo.abnt import texto


@pytest.mark.parametrize("entrada,url,doi", [
    ("https://doi.org/10.1590/abc.123", "https://doi.org/10.1590/abc.123", "10.1590/abc.123"),
    ("doi:10.1590/abc.123", "https://doi.org/10.1590/abc.123", "10.1590/abc.123"),
    ("10.1590/abc.123.", "https://doi.org/10.1590/abc.123", "10.1590/abc.123"),
    ("www.gov.br/saude", "https://www.gov.br/saude", None),
    ("qualquer coisa", None, None),
    ("um título com espaços.com", None, None),
])
def test_normalizar(entrada, url, doi):
    assert metadata.normalizar(entrada) == (url, doi)


def test_doi_vai_ao_crossref_com_sobrenome_estruturado(web):
    web["api.crossref.org"] = Resp(b"", js=json.loads((FIX / "crossref_artigo.json").read_text(encoding="utf-8")))
    ref = metadata.extrair("10.1590/0102-311x00012345")
    assert ref.tipo == "artigo" and ref.fonte == "Crossref"
    assert [a.abnt() for a in ref.autores] == ["SOUZA, Maria de", "LIMA, João Pedro"]
    assert ref.data == date(2024, 2, 15) and ref.precisao == "dia"
    assert "Indicador composto de risco para arboviroses." in texto(ref)      # tags HTML removidas


def test_capitulo_do_crossref(web):
    web["api.crossref.org"] = Resp(b"", js=json.loads((FIX / "crossref_capitulo.json").read_text(encoding="utf-8")))
    ref = metadata.extrair("https://doi.org/10.7476/9788575416000.0004")
    t = texto(ref)
    assert "In: MENDES, C. E.; COSTA, L. da (org.). Epidemiologia aplicada." in t
    assert "Rio de Janeiro: Editora Fiocruz, 2019. p. 45-67." in t


def test_noticia_em_latin1_le_acentos_e_tira_sufixo_do_titulo(web):
    web["agenciabrasil"] = Resp((FIX / "noticia_latin1.html").read_bytes())
    ref = metadata.extrair("https://agenciabrasil.ebc.com.br/saude/noticia")
    assert ref.titulo == "Como a vacina chegou ao interior"
    assert ref.veiculo == "Agência Brasil"
    assert [a.abnt() for a in ref.autores] == ["ANDRADE, Ana Paula"]
    assert ref.data == date(2024, 3, 5) and ref.precisao == "dia"


def test_organizacao_vira_autor_institucional(web):
    web["gov.br"] = Resp((FIX / "pagina_institucional.html").read_bytes())
    ref = metadata.extrair("https://www.gov.br/saude/calendario")
    assert ref.autores == [] and ref.instituicao == "Ministério da Saúde"
    assert texto(ref).startswith("MINISTÉRIO DA SAÚDE. Calendário de vacinação. 2023.")


def test_citation_tags_viram_artigo_com_todos_os_autores(web):
    web["revista"] = Resp((FIX / "artigo_sem_doi.html").read_bytes())
    ref = metadata.extrair("https://revista.org/artigo/1")
    assert ref.tipo == "artigo"
    assert [a.abnt() for a in ref.autores] == ["SILVA, Joana", "PEREIRA NETO, Carlos"]
    assert "Revista de Saúde Coletiva, v. 12, n. 3, p. 101-118, set. 2022." in texto(ref)


def test_site_que_bloqueia_vira_referencia_parcial_com_aviso(web):
    web["site.com"] = Resp(b"", 403)
    ref = metadata.extrair("https://site.com/x")
    assert ref.aviso and "bloqueou" in ref.aviso
    assert ref.url == "https://site.com/x" and ref.veiculo == "site.com"
    assert "título" in ref.faltando()


@pytest.mark.parametrize("status,trecho", [(404, "404"), (500, "erro 500")])
def test_erros_viram_frases(web, status, trecho):
    web["site.com"] = Resp(b"", status)
    with pytest.raises(metadata.FonteIlegivel, match=trecho):
        metadata.extrair("https://site.com/x")


def test_pdf_corrompido_e_avisado(web):
    web["site.com"] = Resp(b"%PDF-1.4 lixo", ctype="application/pdf")
    with pytest.raises(metadata.FonteIlegivel, match="PDF"):
        metadata.extrair("https://site.com/a.pdf")


def test_arquivo_que_nao_e_pagina(web):
    web["site.com"] = Resp(b"PK\x03\x04", ctype="application/zip")
    with pytest.raises(metadata.FonteIlegivel, match="arquivo"):
        metadata.extrair("https://site.com/a.zip")


def test_doi_inexistente(web):
    web["api.crossref.org"] = Resp(b"", 404)
    with pytest.raises(metadata.FonteIlegivel, match="nem no DataCite"):
        metadata.extrair("10.9999/nada")
