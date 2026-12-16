"""ABNT Ref Bot — referências NBR 6023 a partir de um link, direto no Discord.

Rodar:  start.bat (Windows) ou ./start.sh (Linux/Mac). Eles cuidam do resto.
Na mão: python bot.py
"""

from __future__ import annotations

import asyncio
import logging
import os
import sys

import discord
from discord.ext import commands
from dotenv import load_dotenv

# Comandos carregados no boot. Um comando novo = um arquivo em src/cogs/ + uma linha aqui.
COGS = ["src.cogs.referencia"]

load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN", "").strip()
# Opcional: ID de um servidor para os comandos aparecerem na hora durante testes.
SERVIDOR_TESTE = os.getenv("SERVIDOR_TESTE", "").strip()

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(name)s | %(message)s")
log = logging.getLogger("abnt-ref-bot")


class Bot(commands.Bot):
    async def setup_hook(self) -> None:
        for cog in COGS:
            await self.load_extension(cog)
        if SERVIDOR_TESTE.isdigit():
            alvo = discord.Object(id=int(SERVIDOR_TESTE))
            self.tree.copy_global_to(guild=alvo)
            sincronizados = await self.tree.sync(guild=alvo)
            log.info("%d comando(s) no servidor de teste (aparecem na hora)", len(sincronizados))
        else:
            sincronizados = await self.tree.sync()
            log.info("%d comando(s) globais (podem levar alguns minutos na 1ª vez)", len(sincronizados))

    async def on_ready(self) -> None:
        log.info("online como %s", self.user)
        await self.change_presence(activity=discord.Activity(
            type=discord.ActivityType.listening, name="/referencia"))


def main() -> None:
    if not TOKEN or TOKEN == "cole_seu_token_aqui":
        sys.exit("\nDISCORD_TOKEN vazio. Abra o arquivo .env e cole o token do bot depois de DISCORD_TOKEN=\n")
    async def rodar() -> None:
        async with Bot(command_prefix=commands.when_mentioned, intents=discord.Intents.default()) as bot:
            await bot.start(TOKEN)

    try:
        asyncio.run(rodar())
    except discord.LoginFailure:
        sys.exit("\nO Discord recusou o token. Gere outro em Developer Portal > Bot > Reset Token.\n")
    except KeyboardInterrupt:
        print("\nBot encerrado.")


if __name__ == "__main__":
    main()
