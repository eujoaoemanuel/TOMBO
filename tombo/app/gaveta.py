"""A gaveta: referências guardadas no computador, num arquivo JSON legível.

Fica na pasta de dados do usuário (no Windows, %APPDATA%\\Tombo\\gaveta.json), então
sobrevive a atualizações do app. Nada vai para a internet.
"""

from __future__ import annotations

import json
import os
import sys
import uuid
from dataclasses import asdict, fields
from datetime import date
from pathlib import Path

from ..abnt import Autor, Referencia, texto


def pasta_de_dados() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
        pasta = base / "Tombo"
    elif sys.platform == "darwin":
        pasta = Path.home() / "Library" / "Application Support" / "Tombo"
    else:
        pasta = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "tombo"
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta


def para_dict(ref: Referencia) -> dict:
    d = asdict(ref)
    d["autores"] = [[a.sobrenome, a.prenomes] for a in ref.autores]
    d["organizadores"] = [[a.sobrenome, a.prenomes] for a in ref.organizadores]
    for k in ("data", "acesso"):
        d[k] = d[k].isoformat() if d[k] else None
    return d


def de_dict(d: dict) -> Referencia:
    conhecidos = {f.name for f in fields(Referencia)}
    d = {k: v for k, v in d.items() if k in conhecidos}       # arquivo de versão mais nova não quebra
    d["autores"] = [Autor(*a) for a in d.get("autores") or []]
    d["organizadores"] = [Autor(*a) for a in d.get("organizadores") or []]
    for k in ("data", "acesso"):
        d[k] = date.fromisoformat(d[k]) if d.get(k) else None
    return Referencia(**d)


class Gaveta:
    def __init__(self, arquivo: Path | None = None) -> None:
        self.arquivo = arquivo or pasta_de_dados() / "gaveta.json"
        self.fichas: dict[str, Referencia] = {}
        if self.arquivo.exists():
            try:
                bruto = json.loads(self.arquivo.read_text(encoding="utf-8"))
                self.fichas = {f["id"]: de_dict(f["ref"]) for f in bruto.get("fichas", [])}
            except (ValueError, KeyError, TypeError):
                self.arquivo.replace(self.arquivo.with_suffix(".json.corrompido"))   # guarda, não apaga

    def _salvar(self) -> None:
        tmp = self.arquivo.with_suffix(".tmp")
        tmp.write_text(json.dumps({"versao": 1, "fichas": [{"id": i, "ref": para_dict(r)}
                                                            for i, r in self.fichas.items()]},
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.arquivo)                     # troca atômica: nunca fica meio escrito

    def guardar(self, ref: Referencia, ident: str | None = None) -> str:
        ident = ident or uuid.uuid4().hex[:10]
        self.fichas[ident] = ref
        self._salvar()
        return ident

    def tirar(self, ident: str) -> None:
        self.fichas.pop(ident, None)
        self._salvar()

    def em_ordem(self) -> list[tuple[str, Referencia]]:
        """Ordem alfabética, como a NBR 6023 pede para a lista de referências."""
        import unicodedata

        def chave(item):
            t = unicodedata.normalize("NFKD", texto(item[1])).encode("ascii", "ignore").decode().lower()
            return t
        return sorted(self.fichas.items(), key=chave)
