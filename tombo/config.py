"""Ajustes do TOMBO. Tudo que dá para mudar sem mexer no resto do código fica aqui.

Os valores com os.getenv podem vir do arquivo .env (bot) ou das configurações do app.
"""

import os

from dotenv import load_dotenv

load_dotenv()

# Cor da borda do cartão: o pardo das fichas de catálogo de biblioteca.
COR_FICHA = 0xB08D57

# Segundos de espera ao abrir uma página ou consultar uma API.
HTTP_TIMEOUT = 15

# Como o TOMBO se apresenta aos sites. Alguns bloqueiam quem não se identifica.
USER_AGENT = "TOMBO/3.0 (+https://github.com/eujoaoemanuel/TOMBO)"

# E-mail opcional (CONTATO no .env). Crossref e Open Library dão prioridade a quem se identifica.
CONTATO = os.getenv("CONTATO", "").strip()

# IA local, desligada por padrão. Endereço de um servidor compatível com a API da OpenAI
# rodando na própria máquina, ex.: http://127.0.0.1:8080 (llama-server) ou http://127.0.0.1:11434 (Ollama).
IA_URL = os.getenv("TOMBO_IA_URL", "").strip()
IA_MODELO = os.getenv("TOMBO_IA_MODELO", "local").strip() or "local"
IA_TIMEOUT = 60
