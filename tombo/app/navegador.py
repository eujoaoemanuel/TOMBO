"""O TOMBO no navegador: a mesma tela do app de mesa, servida em http://127.0.0.1.

Para quem não quer (ou não pode) instalar o app nem usar o Discord. Roda só na
máquina de quem usa: o servidor escuta apenas em 127.0.0.1 e não aceita chamadas
de outros sites.

Como as chamadas são protegidas:
  * cada execução gera um token aleatório, entregue só dentro da página servida;
    toda chamada à API precisa mandar esse token no cabeçalho X-Tombo-Token.
    Outro site aberto no navegador não consegue ler a página (mesma origem), então
    não tem o token;
  * o cabeçalho Host precisa ser 127.0.0.1 ou localhost na porta certa, o que
    barra o truque de "DNS rebinding" (um domínio externo que aponta para 127.0.0.1);
  * só os métodos da lista PUBLICOS podem ser chamados, e o corpo é limitado.

Rodar:  python navegador.py            (abre o navegador sozinho)
        python navegador.py --porta 9000 --sem-abrir
"""

from __future__ import annotations

import argparse
import json
import logging
import secrets
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from ..abnt import rtf
from .janela import Api, _base

log = logging.getLogger("tombo.navegador")

PUBLICOS = frozenset({"referencia", "corrigir", "guardar", "tirar", "listar", "exportar_rtf",
                      "ia_estado", "ia_baixar", "ia_ligar", "versao"})
MAX_CORPO = 1_000_000          # 1 MB: uma ficha tem poucos KB
TIPOS = {".html": "text/html; charset=utf-8", ".woff2": "font/woff2", ".txt": "text/plain; charset=utf-8"}


class ApiNavegador(Api):
    """Igual à do app; só o .rtf muda: em vez da janela de "Salvar como", vai para o navegador baixar."""

    def exportar_rtf(self) -> dict:
        refs = [r for _, r in self._gaveta.em_ordem()]
        if not refs:
            return {"ok": False, "erro": "A gaveta está vazia."}
        return {"ok": True, "rtf": rtf(refs), "nome": "referencias.rtf"}


def criar_servidor(api, porta: int = 8765, pasta: Path | None = None) -> ThreadingHTTPServer:
    """Monta o servidor sem iniciar. porta=0 escolhe uma livre (usado nos testes)."""
    pasta = pasta or _base()
    token = secrets.token_urlsafe(24)
    pagina = (pasta / "index.html").read_text(encoding="utf-8")
    pagina = pagina.replace("<head>", f'<head>\n<meta name="tombo-token" content="{token}">', 1).encode("utf-8")
    arquivos = {p.name: p for p in (pasta / "fontes").iterdir()} if (pasta / "fontes").is_dir() else {}

    class Handler(BaseHTTPRequestHandler):
        server_version = "TOMBO"

        def log_message(self, fmt, *args):          # sem poluir o terminal a cada pedido
            log.debug(fmt, *args)

        def _host_ok(self) -> bool:
            porta_real = self.server.server_address[1]
            return self.headers.get("Host", "") in {f"127.0.0.1:{porta_real}", f"localhost:{porta_real}"}

        def _responder(self, status: int, corpo: bytes, tipo: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(corpo)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(corpo)

        def _erro(self, status: HTTPStatus) -> None:
            self._responder(status, status.phrase.encode(), "text/plain; charset=utf-8")

        def do_GET(self):  # noqa: N802 - nome exigido pelo http.server
            if not self._host_ok():
                return self._erro(HTTPStatus.FORBIDDEN)
            caminho = self.path.split("?", 1)[0]
            if caminho in ("/", "/index.html"):
                return self._responder(200, pagina, TIPOS[".html"])
            if caminho.startswith("/fontes/") and (arq := arquivos.get(caminho.removeprefix("/fontes/"))):
                return self._responder(200, arq.read_bytes(), TIPOS.get(arq.suffix, "application/octet-stream"))
            self._erro(HTTPStatus.NOT_FOUND)

        def do_POST(self):  # noqa: N802
            if not self._host_ok() or not secrets.compare_digest(self.headers.get("X-Tombo-Token", ""), token):
                return self._erro(HTTPStatus.FORBIDDEN)
            metodo = self.path.removeprefix("/api/")
            if not self.path.startswith("/api/") or metodo not in PUBLICOS:
                return self._erro(HTTPStatus.NOT_FOUND)
            tamanho = int(self.headers.get("Content-Length") or 0)
            if tamanho > MAX_CORPO:
                return self._erro(HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
            try:
                args = json.loads(self.rfile.read(tamanho) or b"{}").get("args", [])
                if not isinstance(args, list):
                    raise ValueError
            except ValueError:
                return self._erro(HTTPStatus.BAD_REQUEST)
            try:
                resultado = getattr(api, metodo)(*args)
            except TypeError:                        # número errado de argumentos
                return self._erro(HTTPStatus.BAD_REQUEST)
            self._responder(200, json.dumps(resultado, ensure_ascii=False).encode("utf-8"),
                            "application/json; charset=utf-8")

    servidor = ThreadingHTTPServer(("127.0.0.1", porta), Handler)
    servidor.token = token
    return servidor


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="navegador.py", description="Abre o TOMBO no navegador, só nesta máquina.")
    ap.add_argument("--porta", type=int, default=8765)
    ap.add_argument("--sem-abrir", action="store_true", help="não abre o navegador sozinho")
    opcoes = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(name)s | %(message)s")

    api = ApiNavegador()
    try:
        servidor = criar_servidor(api, opcoes.porta)
    except OSError:
        servidor = criar_servidor(api, 0)            # porta ocupada: pega outra livre
    endereco = f"http://127.0.0.1:{servidor.server_address[1]}/"
    print(f"\nTOMBO aberto em {endereco}\n(só nesta máquina; Ctrl+C para fechar)\n")
    if not opcoes.sem_abrir:
        threading.Timer(0.6, webbrowser.open, args=(endereco,)).start()
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()
        api._motor.desligar()


if __name__ == "__main__":
    main()
