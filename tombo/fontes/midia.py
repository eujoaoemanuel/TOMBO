"""Vídeo (YouTube, Vimeo) e verbete da Wikipédia: cada um tem uma API que diz o essencial."""

from __future__ import annotations

import re
from datetime import date
from urllib.parse import quote, unquote, urlparse

from bs4 import BeautifulSoup

from ..abnt import Referencia
from .comum import FonteIlegivel, data_de, json_de, limpa, pedir

# ──────────────────────────────────────────────────────────────── vídeo

_YT = re.compile(r"(?:youtube\.com/(?:watch|shorts/|live/|embed/)|youtu\.be/)", re.I)
_VIMEO = re.compile(r"vimeo\.com/\d+", re.I)


def e_video(url: str) -> bool:
    return bool(_YT.search(url) or _VIMEO.search(url))


def _iso_duracao(valor: str | None) -> int | None:
    """'PT1H2M3S' -> 3723."""
    m = re.fullmatch(r"P(?:\d+D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", valor or "")
    if not m or not any(m.groups()):
        return None
    h, mi, s = (int(x or 0) for x in m.groups())
    return h * 3600 + mi * 60 + s


def _detalhes_youtube(url: str) -> tuple[date | None, int | None]:
    """Data e duração ficam em meta tags da própria página (o oEmbed não traz)."""
    try:
        r = pedir(url, quem="O YouTube")
        if r.status_code != 200:
            return None, None
        soup = BeautifulSoup(r.raw.read(2_000_000, decode_content=True), "lxml")
    except FonteIlegivel:
        return None, None
    meta = lambda p: (soup.find("meta", attrs={"itemprop": p}) or {}).get("content")  # noqa: E731
    data, _ = data_de(meta("datePublished") or meta("uploadDate"))
    return data, _iso_duracao(meta("duration"))


def por_video(url: str) -> Referencia:
    if _VIMEO.search(url):
        d = json_de(f"https://vimeo.com/api/oembed.json?url={quote(url, safe='')}", quem="O Vimeo")
        if not d:
            raise FonteIlegivel("O Vimeo não encontrou esse vídeo (pode ser privado).")
        data, _ = data_de(d.get("upload_date"))
        return Referencia(url=url, tipo="video", titulo=limpa(d.get("title")), canal=d.get("author_name"),
                          duracao=d.get("duration") or None, data=data, precisao="ano",
                          acesso=date.today(), fonte="Vimeo")
    d = json_de(f"https://www.youtube.com/oembed?url={quote(url, safe='')}&format=json", quem="O YouTube")
    if not d:
        raise FonteIlegivel("O YouTube não encontrou esse vídeo (pode ser privado ou ter sido removido).")
    data, duracao = _detalhes_youtube(url)
    return Referencia(url=url, tipo="video", titulo=limpa(d.get("title")), canal=d.get("author_name"),
                      duracao=duracao, data=data, precisao="ano", acesso=date.today(), fonte="YouTube")


# ──────────────────────────────────────────────────────────────── Wikipédia

_WIKI = re.compile(r"^https?://([a-z\-]{2,12})\.(?:m\.)?wikipedia\.org/wiki/([^#?]+)", re.I)
OBRA = {"pt": "Wikipédia: a enciclopédia livre", "en": "Wikipedia: the free encyclopedia",
        "es": "Wikipedia: la enciclopedia libre"}


def e_wikipedia(url: str) -> bool:
    return bool(_WIKI.match(url))


def por_wikipedia(url: str) -> Referencia:
    lang, titulo = _WIKI.match(url).groups()
    d = json_de(f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{quote(unquote(titulo), safe='')}",
                quem="A Wikipédia")
    if not d or d.get("type") == "https://mediawiki.org/wiki/HyperSwitch/errors/not_found":
        raise FonteIlegivel("Esse verbete não existe (ou mudou de nome) na Wikipédia.")
    data, precisao = data_de(d.get("timestamp"))           # data da última edição: é a versão que você leu
    return Referencia(
        url=f"https://{lang}.wikipedia.org/wiki/{titulo}" if urlparse(url).netloc.startswith(f"{lang}.m.") else url,
        tipo="verbete",
        titulo=limpa(d.get("title")),
        veiculo=OBRA.get(lang.lower(), "Wikipedia"),
        local="San Francisco, CA",
        editora="Wikimedia Foundation",
        imprenta_inferida=True,
        data=data,
        precisao=precisao,
        acesso=date.today(),
        fonte="Wikipédia",
    )
