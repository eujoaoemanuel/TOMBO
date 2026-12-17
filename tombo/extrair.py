"""Uma entrada qualquer -> Referencia. Decide qual fonte consultar e em que ordem.

  ISBN            -> Open Library / Google Books           (livro)
  DOI             -> Crossref, depois doi.org/DataCite      (artigo, capítulo, livro, tese, dados)
  YouTube, Vimeo  -> oEmbed + meta tags da página           (vídeo)
  Wikipédia       -> API da Wikipédia                       (verbete)
  outro link      -> metadados da página ou do PDF          (site, artigo, trabalho acadêmico)
  título solto    -> busca no Crossref, só com título quase idêntico

Quando a IA local está ligada, ela completa só o que a página deixou em branco
(veja tombo/ia.py para a regra que impede invenção).
"""

from __future__ import annotations

import re

from . import ia
from .abnt import Referencia
from .fontes import doi as fonte_doi
from .fontes import livro, midia, pagina
from .fontes.comum import FonteIlegivel

__all__ = ["FonteIlegivel", "extrair", "normalizar"]


def normalizar(entrada: str) -> tuple[str | None, str | None]:
    """Devolve (url, doi). Aceita link, 'doi:10.x/y', '10.x/y' ou link do doi.org."""
    entrada = entrada.strip().strip("<>")
    doi = pagina.extrair_doi(entrada)
    if entrada.lower().startswith(("http://", "https://")):
        return entrada, doi
    if doi:
        return f"https://doi.org/{doi}", doi
    if re.match(r"^[\w.-]+\.[a-z]{2,}(/|$)", entrada, re.I) and " " not in entrada:   # 'www.site.com/x'
        return "https://" + entrada, None
    return None, None


def extrair(entrada: str, usar_ia: bool = True) -> Referencia:
    entrada = (entrada or "").strip()
    if not entrada:
        raise FonteIlegivel("Mande um link, DOI, ISBN ou o título de um artigo.")

    isbn = livro.achar_isbn(entrada)
    if isbn:
        return livro.por_isbn(isbn)

    url, doi = normalizar(entrada)
    if not url:
        if len(entrada.split()) >= 4:
            achado = fonte_doi.por_titulo(entrada)
            if achado:
                return achado
            raise FonteIlegivel("Não achei um artigo com esse título exato no Crossref. "
                                "Mande o link, o DOI ou o ISBN.")
        raise FonteIlegivel("Mande um link (https://…), um DOI (10.xxxx/…), um ISBN ou o título completo.")

    if doi:
        try:
            return fonte_doi.por_doi(doi, url if "doi.org" not in url else None)
        except FonteIlegivel:
            if "doi.org" in url:
                raise
    if midia.e_wikipedia(url):
        return midia.por_wikipedia(url)
    if midia.e_video(url):
        return midia.por_video(url)

    ref, texto = pagina.ler(url)
    return ia.completar(ref, texto) if usar_ia else ref
