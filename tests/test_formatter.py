from datetime import date

import pytest

from tombo.abnt import Autor, Referencia, markdown, rtf, texto, trechos

HOJE = date(2026, 7, 3)


@pytest.mark.parametrize("nome,abnt", [
    ("João da Silva", "SILVA, João da"),
    ("Ana Paula Andrade", "ANDRADE, Ana Paula"),
    ("Pedro de Alcântara Neto", "ALCÂNTARA NETO, Pedro de"),
    ("Carlos Pereira Filho", "PEREIRA FILHO, Carlos"),
    ("Silva, Joana", "SILVA, Joana"),
    ("Platão", "PLATÃO"),
])
def test_nomes(nome, abnt):
    assert Autor.de_nome(nome).abnt() == abnt


def test_pagina_com_autor_e_data_completa():
    ref = Referencia(url="https://agenciabrasil.ebc.com.br/x", titulo="Como a vacina chegou ao interior",
                     autores=[Autor.de_nome("Ana Paula Andrade")], veiculo="Agência Brasil",
                     data=date(2024, 3, 5), precisao="dia", acesso=HOJE)
    assert texto(ref) == ("ANDRADE, Ana Paula. Como a vacina chegou ao interior. Agência Brasil, 5 mar. 2024. "
                          "Disponível em: https://agenciabrasil.ebc.com.br/x. Acesso em: 3 jul. 2026.")
    assert ("Como a vacina chegou ao interior", True) in trechos(ref)


def test_autor_institucional_sem_repetir_o_site():
    ref = Referencia(url="https://gov.br/x", titulo="Calendário de vacinação", instituicao="Ministério da Saúde",
                     veiculo="Ministério da Saúde", data=date(2023, 1, 1), acesso=HOJE)
    assert texto(ref).startswith("MINISTÉRIO DA SAÚDE. Calendário de vacinação. 2023. Disponível em:")


def test_sem_autor_entra_pelo_titulo_sem_negrito():
    ref = Referencia(url="https://x.org", titulo="O calendário de vacinação", veiculo="x.org", acesso=HOJE)
    assert texto(ref).startswith("O CALENDÁRIO de vacinação. x.org. Disponível em:")
    assert all(not negrito for _, negrito in trechos(ref))


def test_artigo_destaca_o_periodico_e_nao_o_titulo():
    ref = Referencia(url="https://doi.org/10.1/x", tipo="artigo", titulo="Indicador composto de risco",
                     autores=[Autor("Souza", "Maria de"), Autor("Lima", "João")], veiculo="Cadernos de Saúde Pública",
                     volume="40", numero="2", paginas="1-12", data=date(2024, 2, 15), precisao="dia",
                     doi="10.1/x", acesso=HOJE)
    assert texto(ref) == ("SOUZA, Maria de; LIMA, João. Indicador composto de risco. Cadernos de Saúde Pública, "
                          "v. 40, n. 2, p. 1-12, fev. 2024. DOI: https://doi.org/10.1/x. "
                          "Disponível em: https://doi.org/10.1/x. Acesso em: 3 jul. 2026.")
    negritos = [t for t, n in trechos(ref) if n]
    assert negritos == ["Cadernos de Saúde Pública"]


def test_mais_de_tres_autores_vira_et_al():
    ref = Referencia(titulo="T", autores=[Autor.de_nome(n) for n in ("A B", "C D", "E F", "G H")], acesso=HOJE)
    assert texto(ref).startswith("B, A et al. ")
    assert "al.." not in texto(ref)


def test_titulo_com_interrogacao_nao_ganha_ponto():
    ref = Referencia(titulo="Vale a pena?", autores=[Autor("Lima", "Rui")], veiculo="Blog", data=date(2020, 1, 1))
    assert texto(ref) == "LIMA, Rui. Vale a pena? Blog, 2020."


def test_livro_com_subtitulo_fora_do_negrito_e_imprenta():
    ref = Referencia(tipo="livro", titulo="Metodologia científica", subtitulo="guia prático",
                     autores=[Autor("Silva", "João")], local="São Paulo", editora="Atlas", data=date(2020, 1, 1))
    assert texto(ref) == "SILVA, João. Metodologia científica: guia prático. São Paulo: Atlas, 2020."
    assert trechos(ref)[1] == ("Metodologia científica", True)
    sem = Referencia(tipo="livro", titulo="X", autores=[Autor("Y")])
    assert texto(sem).endswith("[S. l.]: [s. n.], [s. d.].")


def test_capitulo():
    ref = Referencia(tipo="capitulo", titulo="Riscos em saúde pública", autores=[Autor("Ribeiro", "Ana")],
                     organizadores=[Autor("Mendes", "Carlos Eduardo"), Autor.de_partes("da Costa", "Lúcia")],
                     veiculo="Epidemiologia aplicada", local="Rio de Janeiro", editora="Editora Fiocruz",
                     data=date(2019, 1, 1), paginas="45-67")
    assert texto(ref) == ("RIBEIRO, Ana. Riscos em saúde pública. In: MENDES, C. E.; COSTA, L. da (org.). "
                          "Epidemiologia aplicada. Rio de Janeiro: Editora Fiocruz, 2019. p. 45-67.")


def test_markdown_escapa_e_destaca():
    ref = Referencia(titulo="C*digo_fonte", autores=[Autor("X", "Y")], veiculo="Site", data=date(2020, 1, 1))
    md = markdown(ref)
    assert "**C\\*digo\\_fonte**" in md


def test_rtf_mantem_negrito_e_acentos():
    ref = Referencia(titulo="Ação", autores=[Autor("Lima", "Rui")], veiculo="Site", data=date(2020, 1, 1))
    doc = rtf([ref])
    assert doc.startswith("{\\rtf1") and doc.rstrip().endswith("}")
    assert "{\\b A\\u231?\\u227?o}" in doc
    doc.encode("ascii")                         # RTF puro ASCII: abre em qualquer editor


def test_particula_do_crossref_vai_para_os_prenomes():
    assert Autor.de_partes("da Costa", "Lúcia").abnt() == "COSTA, Lúcia da"
    assert Autor.de_partes("van Gogh", "Vincent").abnt() == "GOGH, Vincent van"
    assert Autor.de_partes("Da", "Ming").abnt() == "DA, Ming"          # sobrenome curto não some


@pytest.mark.parametrize("segundos,texto_", [(45, "45 s"), (754, "12 min"), (83, "1 min 23 s"),
                                             (3600, "1 h"), (3723, "1 h 2 min")])
def test_duracao_de_video(segundos, texto_):
    from tombo.abnt import duracao_abnt
    assert duracao_abnt(segundos) == texto_


def test_trabalho_academico_com_local():
    ref = Referencia(tipo="academico", titulo="Máscaras inteiriças Tukúna",
                     autores=[Autor.de_nome("Ubiracy de Souza Araujo")],
                     grau="Dissertação (Mestrado em Ciências Sociais)",
                     veiculo="Fundação Escola de Sociologia e Política de São Paulo", local="São Paulo",
                     data=date(1986, 1, 1))
    assert texto(ref) == ("ARAUJO, Ubiracy de Souza. Máscaras inteiriças Tukúna. 1986. Dissertação (Mestrado em "
                          "Ciências Sociais) – Fundação Escola de Sociologia e Política de São Paulo, São Paulo, 1986.")
    assert ("Máscaras inteiriças Tukúna", True) in trechos(ref)
