"""Páginas comuns e PDFs: o que o próprio site publica sobre si.

Ordem de confiança numa página:
  1. DOI declarado pela página (citation_doi, dc.identifier) -> fonte de DOI.
  2. tags citation_* (revistas, repositórios, bibliotecas digitais de teses);
  3. JSON-LD (schema.org), que a maioria dos portais de notícia publica;
  4. Open Graph, Dublin Core, <time datetime>, rel=author;
  5. o <title>, sem o "| Nome do site" do fim.

Nada é inventado: o que não está na página fica vazio e o cartão pede para revisar.
Se o site bloquear a leitura, sai uma referência parcial com aviso, em vez de erro.
"""

from __future__ import annotations

import io
import json
import re
from datetime import date
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from ..abnt import Autor, Referencia
from . import doi as fonte_doi
from .comum import FonteIlegivel, data_de, limpa, pedir, simplificar

MAX_HTML = 3_000_000
MAX_PDF = 15_000_000
DOI_RE = re.compile(r"\b(10\.\d{4,9}/[^\s\"'<>]+)", re.IGNORECASE)

LD_TIPOS = {"Article", "NewsArticle", "BlogPosting", "ScholarlyArticle", "Report", "WebPage",
            "Book", "Chapter", "MedicalScholarlyArticle", "TechArticle", "AnalysisNewsArticle",
            "ReportageNewsArticle", "Thesis", "VideoObject", "LiveBlogPosting"}
GRAUS = [(r"\btese\b|doctoral|ph\.? ?d", "Tese (Doutorado)"),
         (r"disserta|master", "Dissertação (Mestrado)"),
         (r"\btcc\b|trabalho de conclus|monografia|bachelor", "Trabalho de Conclusão de Curso (Graduação)"),
         (r"especializa", "Monografia (Especialização)")]


def extrair_doi(texto: str) -> str | None:
    m = DOI_RE.search(texto or "")
    return m.group(1).rstrip(".,;)").removesuffix("/") if m else None


# ──────────────────────────────────────────────────────────────── leitura do HTML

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
        for attr in ("name", "property", "itemprop"):
            for tag in soup.find_all("meta", attrs={attr: n}):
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
    bruto = ld.get("author") or ld.get("creator")
    for a in bruto if isinstance(bruto, list) else [bruto] if bruto else []:
        if isinstance(a, dict):
            if a.get("@type") == "Organization":
                instituicao = instituicao or a.get("name")
            elif a.get("name"):
                autores.append(Autor.de_nome(a["name"]))
        elif isinstance(a, str) and not a.startswith("http"):
            autores.append(Autor.de_nome(a))
    return autores, instituicao


def _autores_marcados(soup: BeautifulSoup) -> list[Autor]:
    """Assinatura marcada no HTML (microdados ou rel=author), quando não há metadado."""
    nomes = []
    for el in soup.select('[itemprop="author"] [itemprop="name"], [itemprop="author"][content], a[rel~="author"]'):
        nome = (el.get("content") or el.get_text(" ", strip=True)).strip()
        nome = re.sub(r"^(por|by)\s+", "", nome, flags=re.I)
        if 3 <= len(nome) <= 60 and not nome.startswith("http") and nome not in nomes:
            nomes.append(nome)
    return [Autor.de_nome(n) for n in nomes[:6]]


def _sem_sufixo_do_site(titulo: str, site: str | None, h1: str | None = None) -> str:
    """'Título da matéria | Folha' -> 'Título da matéria'.

    Corta quando o fim bate com o nome do site (sem ligar para acento e espaço, então
    'Diário de Campo' bate com diariodecampo.blog) ou quando o começo é igual ao <h1>.
    """
    junto = lambda t: simplificar(t).replace(" ", "")  # noqa: E731
    for sep in (" | ", " - ", " – ", " — ", " :: "):
        if sep in titulo:
            cabeca, _, cauda = titulo.rpartition(sep)
            if site and (junto(site) in junto(cauda) or junto(cauda) in junto(site)):
                return cabeca.strip()
            if h1 and simplificar(h1) == simplificar(cabeca):
                return cabeca.strip()
    return titulo.strip()


GENERICOS = {"inicio", "home", "pagina inicial", "homepage", "index", "noticia", "noticias", "blog", "artigo",
             "untitled", "sem titulo", "document", "carregando", "loading"}


def titulo_generico(titulo: str | None, site: str | None) -> bool:
    """'Início', 'Home' ou o próprio nome do site não são título de documento."""
    t = simplificar(titulo or "")
    return not t or t in GENERICOS or (bool(site) and t == simplificar(site))


def texto_visivel(soup: BeautifulSoup, limite: int = 6000) -> str:
    """O começo do texto que uma pessoa leria na página (para a IA local, se ligada)."""
    for tag in soup(["script", "style", "noscript", "svg", "nav", "footer", "form", "iframe"]):
        tag.decompose()
    corpo = soup.find("article") or soup.find("main") or soup.body or soup
    return re.sub(r"\s+", " ", corpo.get_text(" ", strip=True))[:limite]


def _grau(*textos: str | None) -> str | None:
    juntos = " ".join(t for t in textos if t).lower()
    for padrao, grau in GRAUS:
        if re.search(padrao, juntos):
            return grau
    return None


def de_html(conteudo: bytes, url: str) -> tuple[Referencia, str]:
    soup = BeautifulSoup(conteudo, "lxml")          # bytes: o lxml respeita o charset declarado
    declarado = extrair_doi(_meta(soup, "citation_doi", "dc.identifier", "DC.identifier", "prism.doi") or "")
    if declarado:
        try:
            return fonte_doi.por_doi(declarado, url), ""
        except FonteIlegivel:
            pass                                      # segue com o que a página tem

    ld = _jsonld(soup)
    host = urlparse(url).netloc.removeprefix("www.")
    site = (_meta(soup, "og:site_name") or _nome_ld(ld.get("publisher"))
            or _meta(soup, "citation_journal_title") or host)

    titulo = (_meta(soup, "citation_title", "dc.title", "DC.title") or ld.get("headline") or ld.get("name")
              or _meta(soup, "og:title", "twitter:title")
              or (soup.title.get_text(strip=True) if soup.title else None))
    h1 = soup.find("h1")
    titulo = _sem_sufixo_do_site(titulo, site, h1.get_text(" ", strip=True) if h1 else None) if titulo else None
    if titulo_generico(titulo, site):
        titulo = h1.get_text(" ", strip=True) if h1 and not titulo_generico(h1.get_text(), site) else None

    autores = [Autor.de_nome(a) for a in _metas(soup, "citation_author", "dc.creator", "DC.creator")]
    instituicao = None
    if not autores:
        autores, instituicao = _autores_ld(ld)
    if not autores and not instituicao:
        a = _meta(soup, "author", "article:author", "parsely-author", "sailthru.author")
        if a and not a.startswith("http"):
            autores = [Autor.de_nome(x) for x in re.split(r"\s*(?:;|,| e | and )\s*", a) if x]
    if not autores and not instituicao:
        autores = _autores_marcados(soup)

    tempo = soup.find("time", attrs={"datetime": True})
    data, precisao = data_de(
        _meta(soup, "citation_publication_date", "citation_date", "citation_online_date")
        or ld.get("datePublished") or ld.get("dateCreated")
        or _meta(soup, "article:published_time", "datePublished", "parsely-pub-date", "sailthru.date",
                 "dc.date.issued", "DC.date.issued", "dcterms.created", "dc.date", "DC.date", "date", "pubdate")
        or (tempo.get("datetime") if tempo else None))

    revista = _meta(soup, "citation_journal_title")
    escola = _meta(soup, "citation_dissertation_institution", "citation_technical_report_institution")
    grau = _grau(_meta(soup, "citation_dissertation_name", "dc.type", "DC.type"),
                 ld.get("@type") if ld.get("@type") == "Thesis" else None) if (escola or ld.get("@type") == "Thesis") \
        else None
    first, last = _meta(soup, "citation_firstpage"), _meta(soup, "citation_lastpage")

    if escola or grau:
        tipo, veiculo = "academico", escola or _nome_ld(ld.get("sourceOrganization")) or site
    elif revista:
        tipo, veiculo = "artigo", revista
    else:
        tipo, veiculo = "site", site
    ref = Referencia(
        url=url, tipo=tipo, titulo=limpa(titulo), autores=autores, instituicao=instituicao, veiculo=veiculo,
        grau=grau, volume=_meta(soup, "citation_volume"), numero=_meta(soup, "citation_issue"),
        paginas=f"{first}-{last}" if first and last else first, data=data, precisao=precisao,
        acesso=date.today(), fonte="página",
    )
    return ref, texto_visivel(soup)


# ──────────────────────────────────────────────────────────────── PDF

_TITULO_LIXO = re.compile(r"(\.(docx?|odt|tex|pdf|indd)$|^microsoft (word|powerpoint)|^untitled|^sem t[ií]tulo"
                          r"|^documento\d*$|^slide \d+)", re.I)


def de_pdf(conteudo: bytes, url: str) -> tuple[Referencia, str]:
    """PDF de artigo quase sempre traz o DOI na primeira página; o resto vem dos metadados do arquivo."""
    from pypdf import PdfReader  # só carrega quando aparece um PDF
    from pypdf.errors import PdfReadError

    try:
        pdf = PdfReader(io.BytesIO(conteudo))
        texto = " ".join((p.extract_text() or "") for p in pdf.pages[:2])
        info = pdf.metadata or {}
    except (PdfReadError, ValueError, KeyError) as e:
        raise FonteIlegivel("Esse PDF está protegido ou corrompido; não consegui ler.") from e
    texto = re.sub(r"\s+", " ", texto)
    achado = extrair_doi(texto)
    if achado:
        try:
            return fonte_doi.por_doi(achado, url), texto
        except FonteIlegivel:
            pass
    titulo = limpa(info.get("/Title"))
    if titulo and _TITULO_LIXO.search(titulo):
        titulo = None
    autor = limpa(info.get("/Author"))
    data, precisao = None, "ano"
    criado = str(info.get("/CreationDate") or "")
    m = re.match(r"D:(\d{4})(\d{2})(\d{2})", criado)
    if m:
        data, precisao = date(int(m[1]), int(m[2]), int(m[3])), "ano"   # criação do arquivo: só o ano é seguro
    ref = Referencia(
        url=url, tipo="site", titulo=titulo,
        autores=[Autor.de_nome(a) for a in re.split(r"\s*(?:;| and | e )\s*", autor) if a] if autor else [],
        veiculo=urlparse(url).netloc.removeprefix("www."), data=data, precisao=precisao,
        acesso=date.today(), fonte="PDF",
    )
    return ref, texto[:6000]


# ──────────────────────────────────────────────────────────────── entrada

def ler(url: str) -> tuple[Referencia, str]:
    """Referência da página (ou PDF) e o começo do texto dela."""
    r = pedir(url, stream=True)
    tipo = r.headers.get("Content-Type", "text/html").lower()
    pdf = "pdf" in tipo or (urlparse(url).path.lower().endswith(".pdf") and "html" not in tipo)
    try:
        conteudo = r.raw.read(MAX_PDF if pdf else MAX_HTML, decode_content=True)
    except Exception as e:  # noqa: BLE001 - conexão caiu no meio
        raise FonteIlegivel("A conexão caiu enquanto eu lia a página. Tente de novo.") from e

    if r.status_code in (401, 403, 429):
        host = urlparse(url).netloc.removeprefix("www.")
        return Referencia(url=url, veiculo=host, acesso=date.today(), fonte="link",
                          aviso="O site bloqueou a leitura automática, então só o endereço foi aproveitado. "
                                "Abra a página e complete título, autor e data em *Corrigir*."), ""
    if r.status_code == 404:
        raise FonteIlegivel("Essa página não existe (erro 404).")
    if r.status_code >= 400:
        raise FonteIlegivel(f"O site respondeu com erro {r.status_code}.")
    if pdf or conteudo[:5] == b"%PDF-":
        return de_pdf(conteudo, url)
    if not any(x in tipo for x in ("html", "xml")):
        raise FonteIlegivel("Esse link é um arquivo que eu não leio (nem página, nem PDF).")
    return de_html(conteudo, url)
