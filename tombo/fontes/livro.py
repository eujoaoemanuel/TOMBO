"""ISBN -> livro. Open Library primeiro; Google Books quando ela não conhece o livro.

Livro impresso não tem "Disponível em": a referência sai sem URL, como a norma pede.
"""

from __future__ import annotations

import re

from ..abnt import Autor, Referencia
from .comum import FonteIlegivel, data_de, json_de, limpa

_ISBN_RE = re.compile(r"(?:ISBN(?:-1[03])?:?\s*)?\b((?:97[89][\s-]?)?(?:\d[\s-]?){9}[\dXx])\b")


def _valido(isbn: str) -> bool:
    if len(isbn) == 10:
        soma = sum((10 - i) * (10 if c in "Xx" else int(c)) for i, c in enumerate(isbn))
        return soma % 11 == 0
    if len(isbn) == 13 and isbn.isdigit():
        soma = sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(isbn))
        return soma % 10 == 0
    return False


def achar_isbn(texto: str) -> str | None:
    """'ISBN 978-85-7541-600-0' -> '9788575416000' (só se o dígito verificador bater)."""
    if texto.strip().lower().startswith(("http://", "https://", "10.", "doi:")):
        return None
    for m in _ISBN_RE.finditer(texto):
        isbn = re.sub(r"[\s-]", "", m.group(1)).upper()
        if _valido(isbn):
            return isbn
    return None


def _open_library(isbn: str) -> Referencia | None:
    dados = json_de(f"https://openlibrary.org/api/books?bibkeys=ISBN:{isbn}&format=json&jscmd=data",
                    quem="O Open Library")
    livro = (dados or {}).get(f"ISBN:{isbn}")
    if not livro:
        return None
    data, _ = data_de(livro.get("publish_date"))
    nome = lambda lista: (lista or [{}])[0].get("name")  # noqa: E731
    return Referencia(
        tipo="livro",
        titulo=limpa(livro.get("title")),
        subtitulo=limpa(livro.get("subtitle")),
        autores=[Autor.de_nome(a["name"]) for a in livro.get("authors", []) if a.get("name")],
        local=nome(livro.get("publish_places")),
        editora=nome(livro.get("publishers")),
        data=data,
        precisao="ano",
        fonte="Open Library",
    )


def _google_books(isbn: str) -> Referencia | None:
    dados = json_de(f"https://www.googleapis.com/books/v1/volumes?q=isbn:{isbn}", quem="O Google Books")
    itens = (dados or {}).get("items") or []
    if not itens:
        return None
    v = itens[0].get("volumeInfo", {})
    data, _ = data_de(v.get("publishedDate"))
    return Referencia(
        tipo="livro",
        titulo=limpa(v.get("title")),
        subtitulo=limpa(v.get("subtitle")),
        autores=[Autor.de_nome(a) for a in v.get("authors", [])],
        editora=v.get("publisher"),
        data=data,
        precisao="ano",
        fonte="Google Books",
    )


def por_isbn(isbn: str) -> Referencia:
    ref = _open_library(isbn)
    if ref is None or not ref.editora:
        outro = _google_books(isbn)
        if outro and ref:                        # completa o que faltou sem trocar o que já veio
            ref.editora = ref.editora or outro.editora
            ref.autores = ref.autores or outro.autores
            ref.data = ref.data or outro.data
        ref = ref or outro
    if ref is None:
        raise FonteIlegivel(f"Não achei o ISBN {isbn} no Open Library nem no Google Books. "
                            "Livros brasileiros às vezes não estão lá: use *Corrigir* para preencher.")
    return ref
