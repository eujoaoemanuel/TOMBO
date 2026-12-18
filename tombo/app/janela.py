"""O app de mesa: uma janela (pywebview) com a ficha à esquerda e a gaveta à direita.

A interface é HTML (tombo/app/ui/index.html); esta classe ``Api`` é o que o JavaScript
chama via ``window.pywebview.api``. Tudo roda na máquina de quem usa.
"""

from __future__ import annotations

import html
import logging
import sys
import threading
from dataclasses import replace
from datetime import date
from pathlib import Path

from .. import __version__, config
from ..abnt import TIPOS, Autor, data_abnt, rtf, texto, trechos
from ..edicao import data_editavel, eh_instituicao, le_data, origem
from ..extrair import FonteIlegivel, extrair
from . import motor_ia
from .gaveta import Gaveta, de_dict, para_dict

log = logging.getLogger("tombo.app")


def _base() -> Path:
    """Onde estão os arquivos da interface (no .exe do PyInstaller, dentro de _MEIPASS)."""
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent.parent)) / "tombo" / "app" / "ui"


def _html(ref) -> str:
    return "".join(f"<b>{html.escape(t)}</b>" if n else html.escape(t) for t, n in trechos(ref))


def ficha(ref, ident: str | None = None) -> dict:
    """O que a interface precisa para desenhar uma ficha."""
    return {
        "id": ident, "texto": texto(ref), "html": _html(ref), "tipo": TIPOS.get(ref.tipo, ref.tipo),
        "origem": origem(ref), "faltando": ref.faltando(), "aviso": ref.aviso,
        "acesso": data_abnt(ref.acesso or date.today()) if ref.url else None,
        "campos": {
            "autores": "; ".join(f"{a.prenomes} {a.sobrenome}".strip() for a in ref.autores) or (ref.instituicao or ""),
            "titulo": ref.titulo or "", "subtitulo": ref.subtitulo or "", "veiculo": ref.veiculo or "",
            "data": data_editavel(ref),
        },
        "ref": para_dict(ref),
    }


class Api:
    """O que a página pode chamar. Tudo que não é método fica com "_" no nome:
    o pywebview expõe à página cada atributo público e, no Windows, examinar a
    própria janela (ou a gaveta, ou o processo da IA) trava a interface."""

    def __init__(self) -> None:
        self._gaveta = Gaveta()
        self._download = motor_ia.Download()
        self._motor = motor_ia.Motor()
        self._prefs = motor_ia.preferencias()
        self._janela = None
        if self._prefs.get("ia") and motor_ia.instalada():
            threading.Thread(target=self._motor.ligar, daemon=True).start()

    # ── referência ──────────────────────────────────────────────────────
    def referencia(self, entrada: str) -> dict:
        try:
            return {"ok": True, "ficha": ficha(extrair(entrada, usar_ia=bool(self._prefs.get("ia"))))}
        except FonteIlegivel as e:
            return {"ok": False, "erro": str(e)}
        except Exception:  # noqa: BLE001 - nunca um stack trace na tela
            log.exception("falha em %s", entrada)
            return {"ok": False, "erro": "Algo inesperado aconteceu ao ler a fonte. Tente de novo ou use o DOI/ISBN."}

    def corrigir(self, ref: dict, campos: dict) -> dict:
        r = de_dict(ref)
        nomes = [n for n in (x.strip() for x in campos.get("autores", "").split(";")) if n]
        instit = len(nomes) == 1 and eh_instituicao(nomes[0])
        try:
            data, precisao = le_data(campos.get("data", ""))
        except ValueError:
            return {"ok": False, "erro": "Não entendi a data. Use dd/mm/aaaa, mm/aaaa ou só o ano."}
        r = replace(r, autores=[] if instit else [Autor.de_nome(n) for n in nomes],
                    instituicao=nomes[0] if instit else None, titulo=campos.get("titulo", "").strip() or None,
                    subtitulo=campos.get("subtitulo", "").strip() or None,
                    veiculo=campos.get("veiculo", "").strip() or None, data=data, precisao=precisao,
                    fonte="corrigido", aviso=None)
        return {"ok": True, "ficha": ficha(r)}

    # ── gaveta ──────────────────────────────────────────────────────────
    def guardar(self, ref: dict, ident: str | None = None) -> dict:
        ident = self._gaveta.guardar(de_dict(ref), ident)
        return {"ok": True, "id": ident, "gaveta": self.listar()}

    def tirar(self, ident: str) -> list:
        self._gaveta.tirar(ident)
        return self.listar()

    def listar(self) -> list:
        return [ficha(r, i) for i, r in self._gaveta.em_ordem()]

    def exportar_rtf(self) -> dict:
        refs = [r for _, r in self._gaveta.em_ordem()]
        if not refs:
            return {"ok": False, "erro": "A gaveta está vazia."}
        import webview
        destino = self._janela.create_file_dialog(webview.SAVE_DIALOG, save_filename="referencias.rtf",
                                                 file_types=("Documento RTF (*.rtf)",))
        if not destino:
            return {"ok": False, "erro": None}
        caminho = destino if isinstance(destino, str) else destino[0]
        Path(caminho).write_text(rtf(refs), encoding="ascii")
        return {"ok": True, "caminho": caminho}

    # ── IA local ────────────────────────────────────────────────────────
    def ia_estado(self) -> dict:
        return {"ligada": bool(self._prefs.get("ia")), "instalada": motor_ia.instalada(),
                "externa": bool(config.IA_URL) and not self._motor.proc, "rodando": bool(self._motor.proc),
                "download": self._download.estado()}

    def ia_baixar(self) -> dict:
        self._download.comecar()
        return self.ia_estado()

    def ia_ligar(self, ligar: bool) -> dict:
        self._prefs["ia"] = bool(ligar)
        motor_ia.guardar_preferencias(self._prefs)
        if ligar:
            threading.Thread(target=self._motor.ligar, daemon=True).start()
        else:
            self._motor.desligar()
        return self.ia_estado()

    def versao(self) -> str:
        return __version__


def main() -> None:
    import webview

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(name)s | %(message)s")
    api = Api()
    if "--baixar-ia" in sys.argv:                     # chamado pelo instalador, se a pessoa marcou a opção
        api._download._rodar()
        print(api._download.erro or "IA local pronta.")
        return
    api._janela = webview.create_window("TOMBO", str(_base() / "index.html"), js_api=api,
                                       width=1180, height=760, min_size=(880, 560), background_color="#EFE9DC")
    try:
        webview.start(private_mode=False)
    finally:
        api._motor.desligar()


if __name__ == "__main__":
    main()
