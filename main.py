from __future__ import annotations

import logging

import discord
from discord.ext import commands

from commands import c_flick_commands
from config import message_content_intent, panel_channel_id, token
from tickets import c_ticket_error, c_ticket_manager

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("flick")

class c_flick_bot(commands.Bot):
    def __init__(self) -> None:
        intents = discord.Intents.default()
        intents.guilds = True
        intents.message_content = message_content_intent
        super().__init__(command_prefix="!", intents=intents)
        self.tickets = c_ticket_manager(self)
        self.started = False

    async def setup_hook(self) -> None:
        self.tickets.setup_views()
        await self.add_cog(c_flick_commands(self))

    async def on_ready(self) -> None:
        logger.info("FLICK Sales Bot conectado: %s", self.user)
        if self.started:
            return
        self.started = True
        await self.sync_commands()
        await self.publish_panels()

    async def sync_commands(self) -> None:
        for guild in self.guilds:
            try:
                self.tree.copy_global_to(guild=guild)
                await self.tree.sync(guild=guild)
            except discord.HTTPException as error:
                logger.warning("Falha ao sincronizar comandos em %s: %s", guild.name, error)
                continue
            logger.info("Comandos sincronizados em %s", guild.name)

    async def publish_panels(self) -> None:
        published = 0
        for guild in self.guilds:
            if guild.get_channel(panel_channel_id) is None:
                continue
            try:
                channel = await self.tickets.publish_panel(guild)
            except c_ticket_error as error:
                logger.warning("Falha ao publicar o painel em %s: %s", guild.name, error)
                continue
            logger.info("Painel de vendas publicado em #%s (%s)", channel.name, guild.name)
            published += 1
        if published == 0:
            logger.warning("Canal do painel não encontrado. Verifique PANEL_CHANNEL_ID.")

def main() -> None:
    if not token:
        raise RuntimeError("Configure a variável de ambiente DISCORD_TOKEN.")
    c_flick_bot().run(token)

if __name__ == "__main__":
    main()
