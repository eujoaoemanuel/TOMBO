"""Ajustes do bot. Tudo que dá para mudar sem mexer no resto do código fica aqui."""

import os

from dotenv import load_dotenv

load_dotenv()

# Cor da borda do cartão: o pardo das fichas de catálogo de biblioteca.
COR_FICHA = 0xB08D57

# Segundos de espera ao abrir uma página ou consultar o Crossref.
HTTP_TIMEOUT = 15

# Como o bot se apresenta aos sites. Alguns bloqueiam quem não se identifica.
USER_AGENT = "ABNTRefBot/2.0 (+https://github.com/eujoaoemanuel/abnt-ref-bot)"

# E-mail opcional (CONTATO no .env). O Crossref dá prioridade a quem se identifica.
CONTATO = os.getenv("CONTATO", "").strip()
