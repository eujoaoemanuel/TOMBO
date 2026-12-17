"""O que todas as fontes usam: rede com mensagens legíveis, datas e comparação de títulos."""

from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime
from difflib import SequenceMatcher

import requests

from .. import config


class FonteIlegivel(Exception):
    """Erro com mensagem pronta para mostrar a quem pediu a referência."""


def cabecalhos(accept: str | None = None) -> dict[str, str]:
    ua = config.USER_AGENT
    if config.CONTATO:                    # Crossref e Open Library atendem melhor quem se identifica
        ua += f" (mailto:{config.CONTATO})"
    h = {"User-Agent": ua, "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8"}
    if accept:
        h["Accept"] = accept
    return h


def pedir(url: str, *, accept: str | None = None, quem: str = "O site", **kw) -> requests.Response:
    """GET com tempo limite e erros de rede viram frases."""
    try:
        return requests.get(url, headers=cabecalhos(accept), timeout=config.HTTP_TIMEOUT, **kw)
    except requests.exceptions.SSLError as e:
        raise FonteIlegivel("O certificado de segurança desse site é inválido; não abri a página.") from e
    except requests.Timeout as e:
        raise FonteIlegivel(f"{quem} demorou mais de {config.HTTP_TIMEOUT} s para responder.") from e
    except requests.RequestException as e:
        raise FonteIlegivel(f"{quem} não respondeu agora. Confira o link ou tente de novo em instantes.") from e


def json_de(url: str, *, quem: str, accept: str = "application/json") -> dict | list | None:
    """JSON de uma API pública; None quando ela diz que não tem (404)."""
    r = pedir(url, accept=accept, quem=quem)
    if r.status_code == 404:
        return None
    if r.status_code >= 400:
        raise FonteIlegivel(f"{quem} respondeu com erro {r.status_code}. Tente de novo em instantes.")
    try:
        return r.json()
    except ValueError as e:
        raise FonteIlegivel(f"{quem} mandou uma resposta que não consegui ler.") from e


def data_de(valor) -> tuple[date | None, str]:
    """Texto de data -> (data, precisão 'dia' | 'mes' | 'ano')."""
    if not valor:
        return None, "ano"
    valor = str(valor).strip()
    for fmt, prec in (("%Y-%m-%d", "dia"), ("%Y/%m/%d", "dia"), ("%d/%m/%Y", "dia"),
                      ("%Y-%m", "mes"), ("%Y/%m", "mes")):
        try:
            return datetime.strptime(valor[: len(datetime(2000, 10, 10).strftime(fmt))], fmt).date(), prec
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(valor.replace("Z", "+00:00")).date(), "dia"
    except ValueError:
        pass
    for fmt, prec in (("%B %d, %Y", "dia"), ("%d %B %Y", "dia"), ("%b %d, %Y", "dia"), ("%B %Y", "mes")):
        try:                                               # Open Library: "March 3, 2019", "May 2019"
            return datetime.strptime(valor, fmt).date(), prec
        except ValueError:
            continue
    m = re.search(r"\b(1[5-9]\d\d|20\d\d)\b", valor)
    return (date(int(m.group(1)), 1, 1), "ano") if m else (None, "ano")


def data_de_partes(partes) -> tuple[date | None, str]:
    """[[2024, 2, 15]] (Crossref, CSL-JSON) -> (data, precisão)."""
    p = (partes or [[None]])[0] or [None]
    if not p or not p[0]:
        return None, "ano"
    p = [int(x) for x in p]
    return date(p[0], p[1] if len(p) > 1 else 1, p[2] if len(p) > 2 else 1), {1: "ano", 2: "mes"}.get(len(p), "dia")


def simplificar(texto: str) -> str:
    """Para comparar títulos: sem acento, sem pontuação, minúsculo."""
    texto = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", texto.lower()).strip()


def parecido(a: str, b: str) -> float:
    return SequenceMatcher(None, simplificar(a), simplificar(b)).ratio()


def limpa(texto: str | None) -> str | None:
    if not texto:
        return None
    texto = re.sub(r"<[^>]+>", "", str(texto))
    return re.sub(r"\s+", " ", texto).strip() or None
