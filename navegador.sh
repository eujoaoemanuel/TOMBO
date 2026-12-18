#!/usr/bin/env bash
# TOMBO no navegador (Linux/Mac): usa o mesmo .venv do bot e abre http://127.0.0.1:8765
set -e
cd "$(dirname "$0")"
if command -v python3 >/dev/null 2>&1; then PY=python3
elif command -v python >/dev/null 2>&1; then PY=python
else echo "[ERRO] Python nao encontrado. Instale o Python 3.10+."; exit 1; fi
[ -x ".venv/bin/python" ] || "$PY" -m venv .venv
if ! cmp -s requirements.txt .venv/requirements.lock; then
  .venv/bin/python -m pip install -r requirements.txt
  cp requirements.txt .venv/requirements.lock
fi
exec .venv/bin/python navegador.py "$@"
