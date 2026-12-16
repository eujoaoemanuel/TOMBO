"""O comando /referencia e a ficha que ele devolve.

A ficha traz a referência pronta (com o negrito onde a NBR 6023 manda), diz de onde
vieram os dados e o que ficou faltando, e tem três botões:

  Texto puro   a referência num bloco fácil de copiar
  Baixar .rtf  arquivo que abre no Word/Docs com o negrito preservado
  Corrigir     formulário para completar autor, título, veículo ou data
"""

from __future__ import annotations

import asyncio
import io
import logging
import re
from dataclasses import replace
from datetime import date

import discord
from discord import app_commands
from discord.ext import commands

import config

from ..formatter import TIPOS, Autor, Referencia, data_abnt, markdown, rtf, texto
from ..metadata import FonteIlegivel, extrair

log = logging.getLogger("abnt-ref-bot.referencia")


def _ficha(ref: Referencia) -> discord.Embed:
    embed = discord.Embed(title="Referência · ABNT NBR 6023:2018", description=markdown(ref),
                          colour=config.COR_FICHA)
    origem = f"Crossref · DOI {ref.doi}" if ref.fonte == "Crossref" else "metadados da página"
    if ref.fonte == "corrigido":
        origem = "corrigido à mão"
    acesso = ref.acesso or date.today()
    linhas = [("TIPO", TIPOS.get(ref.tipo, ref.tipo)), ("DADOS", origem),
              ("ACESSO", data_abnt(acesso) + (" (hoje)" if acesso == date.today() else ""))]
    largura = max(len(k) for k, _ in linhas)
    embed.add_field(name="Ficha", value="```\n" + "\n".join(f"{k.ljust(largura)}  {v}" for k, v in linhas) + "\n```",
                    inline=False)
    falta = ref.faltando()
    if falta:
        embed.add_field(name="Revisar antes de usar",
                        value=f"Não encontrei: **{', '.join(falta)}**. Use *Corrigir* para completar.",
                        inline=False)
    embed.set_footer(text="Vai colar no Word? Baixe o .rtf — o negrito vai junto.")
    return embed


def _arquivo(ref: Referencia) -> discord.File:
    base = re.sub(r"[^\w]+", "-", (ref.autores[0].sobrenome if ref.autores else ref.titulo or "referencia"))
    nome = f"referencia-{base.strip('-').lower()[:40] or 'abnt'}.rtf"
    return discord.File(io.BytesIO(rtf([ref]).encode("ascii")), filename=nome)


class Correcao(discord.ui.Modal, title="Corrigir referência"):
    def __init__(self, ficha: FichaView) -> None:
        super().__init__(timeout=900)
        self.ficha = ficha
        r = ficha.ref
        self.autores = discord.ui.TextInput(
            label="Autores (separe com ;)", required=False, max_length=400,
            placeholder="Maria da Silva; João Souza Filho — ou o nome da instituição",
            default="; ".join(f"{a.prenomes} {a.sobrenome}".strip() for a in r.autores) or (r.instituicao or ""))
        self.titulo = discord.ui.TextInput(label="Título", max_length=400, default=r.titulo or "")
        self.veiculo = discord.ui.TextInput(label="Site, periódico ou livro", required=False, max_length=200,
                                            default=r.veiculo or "")
        self.data = discord.ui.TextInput(label="Data de publicação", required=False, max_length=10,
                                         placeholder="dd/mm/aaaa, mm/aaaa ou aaaa",
                                         default=_data_editavel(r))
        for campo in (self.autores, self.titulo, self.veiculo, self.data):
            self.add_item(campo)

    async def on_submit(self, interaction: discord.Interaction) -> None:
        nomes = [n for n in (x.strip() for x in self.autores.value.split(";")) if n]
        instit = len(nomes) == 1 and eh_instituicao(nomes[0])
        try:
            data, precisao = _le_data(self.data.value)
        except ValueError:
            await interaction.response.send_message(
                "Não entendi a data. Use dd/mm/aaaa, mm/aaaa ou só o ano.", ephemeral=True)
            return
        self.ficha.ref = replace(
            self.ficha.ref,
            autores=[] if instit else [Autor.de_nome(n) for n in nomes],
            instituicao=nomes[0] if instit else None,
            titulo=self.titulo.value.strip() or None,
            veiculo=self.veiculo.value.strip() or None,
            data=data, precisao=precisao, fonte="corrigido",
        )
        await interaction.response.edit_message(embed=_ficha(self.ficha.ref), view=self.ficha)


INSTITUICOES = ("ministério", "secretaria", "universidade", "instituto", "fundação", "agência", "associação",
                "sociedade", "organização", "conselho", "governo", "prefeitura", "faculdade", "centro",
                "empresa", "banco", "comissão", "university", "institute", "organization", "association")


def eh_instituicao(nome: str) -> bool:
    """'IBGE' ou 'Ministério da Saúde' é instituição; 'Maria da Silva' é pessoa."""
    return nome.isupper() or any(p in nome.lower() for p in INSTITUICOES)


def _data_editavel(r: Referencia) -> str:
    if not r.data:
        return ""
    return {"dia": r.data.strftime("%d/%m/%Y"), "mes": r.data.strftime("%m/%Y")}.get(r.precisao, str(r.data.year))


def _le_data(valor: str) -> tuple[date | None, str]:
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


class FichaView(discord.ui.View):
    def __init__(self, ref: Referencia, dono: int) -> None:
        super().__init__(timeout=1800)
        self.ref, self.dono = ref, dono

    @discord.ui.button(label="Texto puro", style=discord.ButtonStyle.secondary)
    async def puro(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        await interaction.response.send_message(f"```\n{texto(self.ref)}\n```", ephemeral=True)

    @discord.ui.button(label="Baixar .rtf", style=discord.ButtonStyle.primary)
    async def baixar(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        await interaction.response.send_message(
            "Abra no Word, LibreOffice ou Google Docs e copie: o título já vem em negrito.",
            file=_arquivo(self.ref), ephemeral=True)

    @discord.ui.button(label="Corrigir", style=discord.ButtonStyle.secondary)
    async def corrigir(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        if interaction.user.id != self.dono:
            await interaction.response.send_message(
                "Só quem pediu a referência pode corrigir esta ficha. Gere a sua com /referencia.",
                ephemeral=True)
            return
        await interaction.response.send_modal(Correcao(self))


class ReferenciaCog(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @app_commands.command(name="referencia", description="Gera a referência ABNT (NBR 6023) de um link ou DOI.")
    @app_commands.describe(link="Link da página/artigo ou DOI (ex.: 10.1590/S0102-311X2024000100001)")
    async def referencia(self, interaction: discord.Interaction, link: str) -> None:
        await interaction.response.defer(thinking=True)
        try:
            ref = await asyncio.to_thread(extrair, link)
        except FonteIlegivel as e:
            await interaction.followup.send(f"**Não deu para montar essa.** {e}")
            return
        except Exception:  # noqa: BLE001 - nunca mostrar stack trace no canal
            log.exception("falha inesperada em %s", link)
            await interaction.followup.send(
                "**Não deu para montar essa.** Algo inesperado aconteceu ao ler a página; "
                "tente de novo ou use o DOI, se houver.")
            return
        await interaction.followup.send(embed=_ficha(ref), view=FichaView(ref, interaction.user.id))


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(ReferenciaCog(bot))
