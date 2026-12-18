"""Coisas que o bot e o app compartilham para mostrar e corrigir uma referência."""

from __future__ import annotations

import re
from datetime import date

from .abnt import Referencia


def origem(ref: Referencia) -> str:
    """De onde vieram os dados, em uma linha."""
    if ref.fonte == "corrigido":
        return "corrigido à mão"
    if ref.fonte in ("Crossref", "DataCite") and ref.doi:
        return f"{ref.fonte} · DOI {ref.doi}"
    return {"página": "metadados da página", "link": "só o endereço"}.get(ref.fonte, ref.fonte)


INSTITUICOES = ("ministério", "secretaria", "universidade", "instituto", "fundação", "agência", "associação",
                "sociedade", "organização", "conselho", "governo", "prefeitura", "faculdade", "centro",
                "empresa", "banco", "comissão", "university", "institute", "organization", "association")


def eh_instituicao(nome: str) -> bool:
    """'IBGE' ou 'Ministério da Saúde' é instituição; 'Maria da Silva' é pessoa."""
    return nome.isupper() or any(p in nome.lower() for p in INSTITUICOES)


def data_editavel(r: Referencia) -> str:
    if not r.data:
        return ""
    return {"dia": r.data.strftime("%d/%m/%Y"), "mes": r.data.strftime("%m/%Y")}.get(r.precisao, str(r.data.year))


def le_data(valor: str) -> tuple[date | None, str]:
    valor = valor.strip()
    if not valor:
        return None, "ano"
    for padrao, prec in ((r"(\d{1,2})/(\d{1,2})/(\d{4})", "dia"), (r"(\d{1,2})/(\d{4})", "mes"), (r"(\d{4})", "ano")):
        m = re.fullmatch(padrao, valor)
        if m:
            g = [int(x) for x in m.groups()]
            if prec == "dia":
                return date(g[2], g[1], g[0]), prec
            if prec == "mes":
                return date(g[1], g[0], 1), prec
            return date(g[0], 1, 1), prec
    raise ValueError(valor)
