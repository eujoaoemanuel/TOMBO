"""Descobre os dados de uma fonte a partir de um link (ou de um DOI solto).

Ordem de confiança:
  1. DOI (no link, digitado, ou declarado pela própria página) -> API do Crossref,
     que devolve autor, periódico, volume, páginas etc. já estruturados.
  2. Página comum -> metadados que o próprio site publica:
     tags ``citation_*`` (usadas por revistas e repositórios), JSON-LD (schema.org),
     Open Graph e, por último, o ``<title>``.

Quando um dado não existe, ele fica vazio e o cartão avisa o que revisar.
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

import config

from .formatter import Autor, Referencia

DOI_RE = re.compile(r"\b(10\.\d{4,9}/[^\s\"'<>]+)", re.IGNORECASE)
MAX_BYTES = 3_000_000


class FonteIlegivel(Exception):
    """Erro com mensagem pronta para mostrar a quem pediu a referência."""


def _headers() -> dict[str, str]:
    ua = config.USER_AGENT
    if config.CONTATO:                    # o Crossref atende melhor quem se identifica
        ua += f" (mailto:{config.CONTATO})"
    return {"User-Agent": ua, "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8"}


# ──────────────────────────────────────────────────────────────── entrada

def normalizar(entrada: str) -> tuple[str | None, str | None]:
    """Devolve (url, doi). Aceita link, 'doi:10.x/y', '10.x/y' ou link do doi.org."""
    entrada = entrada.strip().strip("<>")
    doi = extrair_doi(entrada)
    if entrada.lower().startswith(("http://", "https://")):
        return entrada, doi
    if doi:
        return f"https://doi.org/{doi}", doi
    if re.match(r"^[\w.-]+\.[a-z]{2,}(/|$)", entrada, re.I):      # 'www.site.com/x' sem https
        return "https://" + entrada, None
    return None, None


def extrair_doi(texto: str) -> str | None:
    m = DOI_RE.search(texto)
    if not m:
        return None
    return m.group(1).rstrip(".,;)").removesuffix("/")


# ──────────────────────────────────────────────────────────────── datas

def _data(valor) -> tuple[date | None, str]:
    """Texto de data -> (data, precisão)."""
    if not valor:
        return None, "ano"
    valor = str(valor).strip()
    for fmt, prec in (("%Y-%m-%d", "dia"), ("%Y/%m/%d", "dia"), ("%d/%m/%Y", "dia"),
                      ("%Y-%m", "mes"), ("%Y/%m", "mes")):
        try:
            return datetime.strptime(valor[: len(datetime.now().strftime(fmt))], fmt).date(), prec
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(valor.replace("Z", "+00:00")).date(), "dia"
    except ValueError:
        pass
    m = re.match(r"^(\d{4})", valor)
    return (date(int(m.group(1)), 1, 1), "ano") if m else (None, "ano")


# ──────────────────────────────────────────────────────────────── Crossref

CROSSREF_TIPO = {"journal-article": "artigo", "book": "livro", "monograph": "livro",
                 "edited-book": "livro", "book-chapter": "capitulo", "proceedings-article": "capitulo",
                 "reference-entry": "capitulo"}


def _autores_crossref(lista) -> list[Autor]:
    out = []
    for a in lista or []:
        if a.get("family"):
            out.append(Autor.de_partes(a["family"], a.get("given", "")))
        elif a.get("name"):                                   # autor institucional/consórcio
            out.append(Autor(a["name"]))
    return out


def buscar_crossref(doi: str, url: str | None) -> Referencia:
    try:
        r = requests.get(f"https://api.crossref.org/works/{doi}", headers=_headers(),
                         timeout=config.HTTP_TIMEOUT)
    except requests.RequestException as e:
        raise FonteIlegivel("O Crossref não respondeu agora. Tente de novo em instantes.") from e
    if r.status_code == 404:
        raise FonteIlegivel(f"O DOI {doi} não existe no Crossref. Confira se foi copiado inteiro.")
    r.raise_for_status()
    m = r.json()["message"]

    partes = (m.get("issued") or m.get("published-print") or m.get("published-online") or {}).get(
        "date-parts", [[None]])[0]
    data, precisao = None, "ano"
    if partes and partes[0]:
        precisao = {1: "ano", 2: "mes"}.get(len(partes), "dia")
        data = date(partes[0], partes[1] if len(partes) > 1 else 1, partes[2] if len(partes) > 2 else 1)

    tipo = CROSSREF_TIPO.get(m.get("type", ""), "artigo")
    first = lambda k: (m.get(k) or [None])[0]  # noqa: E731
    return Referencia(
        url=url or f"https://doi.org/{doi}",
        tipo=tipo,
        titulo=first("title"),
        subtitulo=first("subtitle"),
        autores=_autores_crossref(m.get("author")),
        veiculo=first("container-title"),
        organizadores=_autores_crossref(m.get("editor")),
        local=m.get("publisher-location"),
        editora=m.get("publisher") if tipo in ("livro", "capitulo") else None,
        volume=m.get("volume"),
        numero=m.get("issue"),
        paginas=(m.get("page") or "").replace("–", "-") or None,
        data=data,
        precisao=precisao,
        doi=doi,
        acesso=date.today(),
        fonte="Crossref",
    )


# ──────────────────────────────────────────────────────────────── páginas comuns

LD_TIPOS = {"Article", "NewsArticle", "BlogPosting", "ScholarlyArticle", "Report", "WebPage",
            "Book", "Chapter", "MedicalScholarlyArticle", "TechArticle", "AnalysisNewsArticle"}


def _jsonld(soup: BeautifulSoup) -> dict:
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or "")
        except (json.JSONDecodeError, TypeError):
            continue
        candidatos = data if isinstance(data, list) else data.get("@graph", [data])
        for c in candidatos:
            if not isinstance(c, dict):
                continue
            tipos = c.get("@type")
            tipos = set(tipos) if isinstance(tipos, list) else {tipos}
            if tipos & LD_TIPOS:
                return c
    return {}


def _metas(soup: BeautifulSoup, *nomes: str) -> list[str]:
    """Todos os valores das meta tags pedidas (citation_author aparece uma vez por autor)."""
    out = []
    for n in nomes:
        for tag in soup.find_all("meta", attrs={"name": n}) + soup.find_all("meta", attrs={"property": n}):
            v = (tag.get("content") or "").strip()
            if v and v not in out:
                out.append(v)
    return out


def _meta(soup: BeautifulSoup, *nomes: str) -> str | None:
    v = _metas(soup, *nomes)
    return v[0] if v else None


def _nome_ld(x) -> str | None:
    if isinstance(x, dict):
        return x.get("name")
    if isinstance(x, list) and x:
        return _nome_ld(x[0])
    return x if isinstance(x, str) else None


def _autores_ld(ld: dict) -> tuple[list[Autor], str | None]:
    """Pessoas viram autores; Organization vira autor institucional."""
    autores, instituicao = [], None
    bruto = ld.get("author")
    for a in bruto if isinstance(bruto, list) else [bruto] if bruto else []:
        if isinstance(a, dict):
            if a.get("@type") == "Organization":
                instituicao = instituicao or a.get("name")
            elif a.get("name"):
                autores.append(Autor.de_nome(a["name"]))
        elif isinstance(a, str) and not a.startswith("http"):
            autores.append(Autor.de_nome(a))
    return autores, instituicao


def _sem_sufixo_do_site(titulo: str, site: str | None) -> str:
    """'Título da matéria | Folha' -> 'Título da matéria'."""
    for sep in (" | ", " - ", " – ", " — ", " :: "):
        if sep in titulo:
            cabeca, _, cauda = titulo.rpartition(sep)
            if site and (site.lower() in cauda.lower() or cauda.lower() in site.lower()):
                return cabeca.strip()
    return titulo.strip()


def raspar_html(url: str) -> Referencia:
    try:
        r = requests.get(url, headers=_headers(), timeout=config.HTTP_TIMEOUT, stream=True)
        conteudo = r.raw.read(MAX_BYTES, decode_content=True)
    except requests.exceptions.SSLError as e:
        raise FonteIlegivel("O certificado de segurança desse site é inválido; não abri a página.") from e
    except requests.Timeout as e:
        raise FonteIlegivel(f"O site demorou mais de {config.HTTP_TIMEOUT} s para responder.") from e
    except requests.RequestException as e:
        raise FonteIlegivel("Não consegui conectar a esse endereço. Confira se o link abre no navegador.") from e
    if r.status_code in (401, 403):
        raise FonteIlegivel("O site bloqueou a leitura automática (acesso negado). "
                            "Se for artigo, tente pelo DOI.")
    if r.status_code == 404:
        raise FonteIlegivel("Essa página não existe (erro 404).")
    if r.status_code >= 400:
        raise FonteIlegivel(f"O site respondeu com erro {r.status_code}.")
    if "html" not in r.headers.get("Content-Type", "html"):
        raise FonteIlegivel("Esse link não é uma página (parece um arquivo). "
                            "Para PDF de artigo, use o DOI ou a página do artigo.")

    soup = BeautifulSoup(conteudo, "lxml")          # bytes: o lxml respeita o charset declarado
    declarado = extrair_doi(_meta(soup, "citation_doi", "dc.identifier", "DC.identifier", "prism.doi") or "")
    if declarado:
        try:
            return buscar_crossref(declarado, url)
        except FonteIlegivel:
            pass                                      # segue com o que a página tem

    ld = _jsonld(soup)
    host = urlparse(url).netloc.removeprefix("www.")
    site = (_meta(soup, "og:site_name") or _nome_ld(ld.get("publisher"))
            or _meta(soup, "citation_journal_title") or host)

    titulo = (_meta(soup, "citation_title") or ld.get("headline") or ld.get("name")
              or _meta(soup, "og:title", "dc.title", "DC.title", "twitter:title")
              or (soup.title.get_text(strip=True) if soup.title else None))
    titulo = _sem_sufixo_do_site(titulo, site) if titulo else None

    autores = [Autor.de_nome(a) for a in _metas(soup, "citation_author", "dc.creator", "DC.creator")]
    instituicao = None
    if not autores:
        autores, instituicao = _autores_ld(ld)
    if not autores and not instituicao:
        a = _meta(soup, "author", "article:author")
        if a and not a.startswith("http"):
            autores = [Autor.de_nome(x) for x in re.split(r"\s*(?:;|,| e | and )\s*", a) if x]

    data, precisao = _data(_meta(soup, "citation_publication_date", "citation_date")
                           or ld.get("datePublished")
                           or _meta(soup, "article:published_time", "dc.date", "DC.date", "date"))

    revista = _meta(soup, "citation_journal_title")
    first, last = _meta(soup, "citation_firstpage"), _meta(soup, "citation_lastpage")
    return Referencia(
        url=url,
        tipo="artigo" if revista else "site",
        titulo=titulo,
        autores=autores,
        instituicao=instituicao,
        veiculo=revista or site,
        volume=_meta(soup, "citation_volume"),
        numero=_meta(soup, "citation_issue"),
        paginas=f"{first}-{last}" if first and last else first,
        data=data,
        precisao=precisao,
        acesso=date.today(),
        fonte="página",
    )


# ──────────────────────────────────────────────────────────────── entrada única

def extrair(entrada: str) -> Referencia:
    url, doi = normalizar(entrada)
    if not url:
        raise FonteIlegivel("Mande um link (https://…) ou um DOI (10.xxxx/…).")
    if doi:
        try:
            return buscar_crossref(doi, url if "doi.org" not in url else None)
        except FonteIlegivel:
            if "doi.org" in url:
                raise
    return raspar_html(url)
