"""A IA local do app: baixa uma vez, liga junto com o app, desliga ao fechar.

Dois arquivos, ambos de fontes oficiais, guardados na pasta de dados do TOMBO:
  - llama-server (llama.cpp, licença MIT), versão para CPU — não precisa de placa de vídeo;
  - Qwen2.5-1.5B-Instruct em GGUF Q4_K_M (Apache 2.0), cerca de 1,1 GB.

Quem já usa Ollama ou LM Studio pode apontar para eles em vez de baixar (TOMBO_IA_URL).
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import zipfile
from pathlib import Path

import requests

from .. import config
from .gaveta import pasta_de_dados

MODELO_URL = ("https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/"
              "qwen2.5-1.5b-instruct-q4_k_m.gguf")
MODELO_ARQ = "qwen2.5-1.5b-instruct-q4_k_m.gguf"
RELEASES = "https://api.github.com/repos/ggml-org/llama.cpp/releases/latest"


def pasta() -> Path:
    p = pasta_de_dados() / "ia"
    p.mkdir(exist_ok=True)
    return p


def _servidor() -> Path | None:
    nome = "llama-server.exe" if sys.platform == "win32" else "llama-server"
    achados = list(pasta().rglob(nome))
    return achados[0] if achados else None


def instalada() -> bool:
    return _servidor() is not None and (pasta() / MODELO_ARQ).exists()


def _asset_do_sistema(assets: list[dict]) -> dict | None:
    """O pacote só-CPU do llama.cpp para este sistema (ex.: llama-b6000-bin-win-cpu-x64.zip)."""
    if sys.platform == "win32":
        alvo = "-bin-win-cpu-x64.zip"
    elif sys.platform == "darwin":
        alvo = "-bin-macos-arm64" if os.uname().machine == "arm64" else "-bin-macos-x64"
    else:
        alvo = "-bin-ubuntu-x64"
    for a in assets:
        if a["name"].startswith("llama-") and alvo in a["name"] and a["name"].endswith((".zip", ".tar.gz")):
            return a
    return None


class Download:
    """Baixa em segundo plano e conta o progresso (o app pergunta de tempos em tempos)."""

    def __init__(self) -> None:
        self.etapa, self.feito, self.total, self.erro, self.pronto = "", 0, 0, None, False
        self._t: threading.Thread | None = None

    def estado(self) -> dict:
        return {"etapa": self.etapa, "feito": self.feito, "total": self.total, "erro": self.erro,
                "pronto": self.pronto, "rodando": bool(self._t and self._t.is_alive())}

    def comecar(self) -> None:
        if self._t and self._t.is_alive():
            return
        self.erro, self.pronto = None, False
        self._t = threading.Thread(target=self._rodar, daemon=True)
        self._t.start()

    def _baixar(self, url: str, destino: Path, etapa: str) -> None:
        self.etapa, self.feito, self.total = etapa, 0, 0
        parcial = destino.with_suffix(destino.suffix + ".parte")
        with requests.get(url, stream=True, timeout=30, headers={"User-Agent": config.USER_AGENT}) as r:
            r.raise_for_status()
            self.total = int(r.headers.get("Content-Length") or 0)
            with open(parcial, "wb") as f:
                for bloco in r.iter_content(1 << 20):
                    f.write(bloco)
                    self.feito += len(bloco)
        parcial.replace(destino)

    def _rodar(self) -> None:
        try:
            if _servidor() is None:
                self.etapa = "procurando a versão mais nova do llama.cpp"
                rel = requests.get(RELEASES, timeout=20, headers={"User-Agent": config.USER_AGENT}).json()
                asset = _asset_do_sistema(rel.get("assets", []))
                if not asset:
                    raise RuntimeError("não achei o pacote do llama.cpp para este sistema")
                pacote = pasta() / asset["name"]
                self._baixar(asset["browser_download_url"], pacote, "baixando o motor (llama.cpp)")
                destino = pasta() / "llama"
                shutil.rmtree(destino, ignore_errors=True)
                if pacote.name.endswith(".zip"):
                    with zipfile.ZipFile(pacote) as z:
                        z.extractall(destino)
                else:
                    shutil.unpack_archive(pacote, destino)
                pacote.unlink()
                srv = _servidor()
                if srv and sys.platform != "win32":
                    srv.chmod(0o755)
            if not (pasta() / MODELO_ARQ).exists():
                self._baixar(MODELO_URL, pasta() / MODELO_ARQ, "baixando o modelo (≈1,1 GB)")
            self.etapa, self.pronto = "pronto", True
        except Exception as e:  # noqa: BLE001 - vira mensagem na tela
            self.erro = f"Não consegui baixar: {e}"


def _porta_livre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Motor:
    """Liga o llama-server só no 127.0.0.1 (ninguém de fora da máquina acessa)."""

    def __init__(self) -> None:
        self.proc: subprocess.Popen | None = None
        self.url = ""

    def ligar(self, espera: float = 60) -> bool:
        if self.proc and self.proc.poll() is None:
            return True
        if config.IA_URL and not self.proc:          # já existe um servidor configurado (Ollama, LM Studio…)
            return True
        srv = _servidor()
        if not srv or not instalada():
            return False
        porta = _porta_livre()
        extra = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
        self.proc = subprocess.Popen(
            [str(srv), "-m", str(pasta() / MODELO_ARQ), "--host", "127.0.0.1", "--port", str(porta),
             "-c", "4096", "-t", str(max(1, (os.cpu_count() or 2) // 2))],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=srv.parent, **extra)
        self.url = f"http://127.0.0.1:{porta}"
        fim = time.time() + espera
        while time.time() < fim and self.proc.poll() is None:
            try:
                if requests.get(self.url + "/health", timeout=2).status_code == 200:
                    config.IA_URL = self.url
                    return True
            except requests.RequestException:
                pass
            time.sleep(0.5)
        self.desligar()
        return False

    def desligar(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        if self.url and config.IA_URL == self.url:
            config.IA_URL = ""
        self.proc, self.url = None, ""


def preferencias() -> dict:
    arq = pasta_de_dados() / "preferencias.json"
    try:
        return json.loads(arq.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def guardar_preferencias(p: dict) -> None:
    (pasta_de_dados() / "preferencias.json").write_text(json.dumps(p, ensure_ascii=False), encoding="utf-8")
