from __future__ import annotations

import logging
from typing import TYPE_CHECKING

import discord
from discord import app_commands
from discord.ext import commands

from embeds import notice_embed, tickets_overview_embed
from tickets import c_ticket_error, c_ticket_manager, is_staff_member

if TYPE_CHECKING:
    from main import c_flick_bot

logger = logging.getLogger("flick.commands")

def staff_only():
    async def predicate(interaction: discord.Interaction) -> bool:
        return isinstance(interaction.user, discord.Member) and is_staff_member(interaction.user)
    return app_commands.check(predicate)

class c_flick_commands(commands.Cog):
    def __init__(self, bot: c_flick_bot) -> None:
        self.bot = bot
        self.manager: c_ticket_manager = bot.tickets

    async def cog_app_command_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError) -> None:
        original = error.original if isinstance(error, app_commands.CommandInvokeError) else error
        if isinstance(error, app_commands.CheckFailure):
            embed = notice_embed("error", "Acesso restrito", "Apenas membros da equipe podem usar este comando.")
        elif isinstance(original, c_ticket_error):
            embed = notice_embed("warning", "Atenção", str(original))
        else:
            command_name = interaction.command.qualified_name if interaction.command is not None else "desconhecido"
            logger.error("Erro no comando /%s", command_name, exc_info=original)
            embed = notice_embed("error", "Erro inesperado", "Não foi possível concluir o comando. Tente novamente em instantes.")
        if interaction.response.is_done():
            await interaction.followup.send(embed=embed, ephemeral=True)
            return
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="painel", description="Republica o painel de vendas no canal configurado.")
    @app_commands.guild_only()
    @staff_only()
    async def panel_command(self, interaction: discord.Interaction) -> None:
        await interaction.response.defer(ephemeral=True)
        if interaction.guild is None:
            raise c_ticket_error("Este comando só funciona em servidores.")
        channel = await self.manager.publish_panel(interaction.guild)
        await interaction.followup.send(embed=notice_embed("success", "Painel publicado", f"O painel de vendas foi republicado em {channel.mention}."), ephemeral=True)

    @app_commands.command(name="tickets", description="Lista os tickets abertos no servidor.")
    @app_commands.guild_only()
    @staff_only()
    async def tickets_command(self, interaction: discord.Interaction) -> None:
        if interaction.guild is None:
            raise c_ticket_error("Este comando só funciona em servidores.")
        category = self.manager.resolve_category(interaction.guild)
        entries = self.manager.open_tickets(category)
        await interaction.response.send_message(embed=tickets_overview_embed(entries), ephemeral=True)
