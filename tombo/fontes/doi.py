"""DOI e título de artigo: Crossref primeiro, depois o próprio doi.org (DataCite, mEDRA…).

O Crossref cobre a maior parte dos periódicos; DOIs de repositórios (Zenodo, Figshare,
dados de pesquisa) são do DataCite. O doi.org responde por todos eles em CSL-JSON
quando a gente pede com o cabeçalho certo, então é a segunda tentativa.
"""

from __future__ import annotations

from datetime import date
from urllib.parse import quote

from ..abnt import Autor, Referencia
from .comum import FonteIlegivel, data_de_partes, json_de, limpa, parecido

CROSSREF_TIPO = {"journal-article": "artigo", "book": "livro", "monograph": "livro", "edited-book": "livro",
                 "book-chapter": "capitulo", "proceedings-article": "capitulo", "reference-entry": "capitulo",
                 "dissertation": "academico", "posted-content": "site", "report": "site", "dataset": "site"}
CSL_TIPO = {"article-journal": "artigo", "book": "livro", "chapter": "capitulo", "paper-conference": "capitulo",
            "entry-encyclopedia": "capitulo", "thesis": "academico"}


def _autores(lista) -> list[Autor]:
    out = []
    for a in lista or []:
        if a.get("family"):
            out.append(Autor.de_partes(a["family"], a.get("given", "")))
        elif a.get("name") or a.get("literal"):            # autor institucional / consórcio
            out.append(Autor(a.get("name") or a["literal"]))
    return out


def _primeiro(valor):
    return (valor or [None])[0] if isinstance(valor, list) else valor


def de_crossref(m: dict, doi: str, url: str | None) -> Referencia:
    """Registro 'message' da API do Crossref -> Referencia."""
    data, precisao = data_de_partes((m.get("issued") or m.get("published-print")
                                     or m.get("published-online") or {}).get("date-parts"))
    tipo = CROSSREF_TIPO.get(m.get("type", ""), "artigo")
    instituicao = None
    if tipo == "academico":
        instituicao = _primeiro([i.get("name") for i in m.get("institution", []) if i.get("name")]) \
            or m.get("publisher")
    return Referencia(
        url=url or f"https://doi.org/{doi}",
        tipo=tipo,
        titulo=limpa(_primeiro(m.get("title"))),
        subtitulo=limpa(_primeiro(m.get("subtitle"))),
        autores=_autores(m.get("author")),
        veiculo=instituicao or limpa(_primeiro(m.get("container-title"))),
        organizadores=_autores(m.get("editor")),
        local=m.get("publisher-location"),
        editora=m.get("publisher") if tipo in ("livro", "capitulo") else None,
        grau={"phd": "Tese (Doutorado)", "masters": "Dissertação (Mestrado)"}.get(
            (m.get("degree") or [""])[0].lower()) if tipo == "academico" else None,
        volume=m.get("volume"),
        numero=m.get("issue"),
        paginas=(m.get("page") or "").replace("–", "-") or None,
        data=data,
        precisao=precisao,
        doi=doi,
        acesso=date.today(),
        fonte="Crossref",
    )


def de_csl(m: dict, doi: str, url: str | None, fonte: str = "DataCite") -> Referencia:
    """CSL-JSON (o que o doi.org devolve para qualquer agência) -> Referencia."""
    data, precisao = data_de_partes((m.get("issued") or {}).get("date-parts"))
    tipo = CSL_TIPO.get(m.get("type", ""), "site")
    titulo = limpa(_primeiro(m.get("title")))
    subtitulo = None
    if titulo and ": " in titulo and tipo in ("livro", "academico"):
        titulo, subtitulo = (x.strip() for x in titulo.split(": ", 1))
    return Referencia(
        url=url or f"https://doi.org/{doi}",
        tipo=tipo,
        titulo=titulo,
        subtitulo=subtitulo,
        autores=_autores(m.get("author")),
        veiculo=limpa(_primeiro(m.get("container-title"))) or (m.get("publisher") if tipo in ("site", "academico")
                                                               else None),
        organizadores=_autores(m.get("editor")),
        local=m.get("publisher-place"),
        editora=m.get("publisher") if tipo in ("livro", "capitulo") else None,
        grau=m.get("genre") if tipo == "academico" else None,
        volume=m.get("volume"),
        numero=m.get("issue"),
        paginas=(m.get("page") or "").replace("–", "-") or None,
        data=data,
        precisao=precisao,
        doi=doi,
        acesso=date.today(),
        fonte=fonte,
    )


def por_doi(doi: str, url: str | None = None) -> Referencia:
    achado = json_de(f"https://api.crossref.org/works/{quote(doi, safe='/')}", quem="O Crossref")
    if achado:
        return de_crossref(achado["message"], doi, url)
    csl = json_de(f"https://doi.org/{quote(doi, safe='/')}", quem="O doi.org",
                  accept="application/vnd.citationstyles.csl+json")
    if isinstance(csl, dict) and (csl.get("title") or csl.get("author")):
        return de_csl(csl, doi, url)
    raise FonteIlegivel(f"O DOI {doi} não existe no Crossref nem no DataCite. Confira se foi copiado inteiro.")


def por_titulo(titulo: str) -> Referencia | None:
    """Título digitado -> artigo do Crossref, só quando o título bate quase letra por letra.

    A busca do Crossref sempre devolve *alguma coisa*; aceitar o primeiro resultado daria
    referência errada com cara de certa. Por isso a régua alta.
    """
    achado = json_de(f"https://api.crossref.org/works?rows=5&query.bibliographic={quote(titulo)}",
                     quem="O Crossref")
    for m in ((achado or {}).get("message") or {}).get("items", []):
        candidato = " ".join(filter(None, [_primeiro(m.get("title")), _primeiro(m.get("subtitle"))]))
        if candidato and max(parecido(titulo, candidato), parecido(titulo, _primeiro(m.get("title")) or "")) >= 0.92:
            return de_crossref(m, m["DOI"], None)
    return None
