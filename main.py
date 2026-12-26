import os
import re

import discord
from discord.ext import commands

# ==========================================
# FLICK SALES BOT
# ==========================================

TOKEN = os.getenv("DISCORD_TOKEN")

PANEL_CHANNEL_ID = int(os.getenv("PANEL_CHANNEL_ID", "1585775261314580530"))
TICKET_CATEGORY_ID = int(os.getenv("TICKET_CATEGORY_ID", "1586318058123694160"))

# Opcional: ID do cargo da equipe (0 = desativado)
STAFF_ROLE_ID = int(os.getenv("STAFF_ROLE_ID", "0"))

COLOR = 0x06245F

PRODUCTS = {
    "exclusive": {
        "name": "FLICK EXCLUSIVE",
        "price": "R$ 150,00",
        "english_price": "BRL 150.00",
    },
    "essential": {
        "name": "FLICK ESSENTIAL",
        "price": "R$ 49,90",
        "english_price": "BRL 49.90",
    },
}


# ==========================================
# EMBEDS
# ==========================================

def create_panel():

    embed = discord.Embed(
        title="FLICK — OFFICIAL STORE",
        description=(
            "**COMPETITIVE EDITION**\n\n"
            "🇧🇷 **SELECIONE SEU PRODUTO**\n"
            "Escolha uma das opções abaixo para iniciar "
            "seu atendimento de compra.\n\n"
            "🇺🇸 **SELECT YOUR PRODUCT**\n"
            "Choose one of the options below to start "
            "your purchase ticket.\n\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            "**FLICK EXCLUSIVE**\n"
            "`R$ 150,00` • Bypass incluso\n\n"
            "**FLICK ESSENTIAL**\n"
            "`R$ 49,90` • Bypass incluso\n\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "*FLICK © 2026 • OFFICIAL STORE*"
        ),
        color=COLOR
    )

    embed.set_footer(
        text="FLICK • Secure Purchase System"
    )

    return embed

# ==========================================
# NUMERAÇÃO DAS VENDAS
# ==========================================

SALE_NAME_RE = re.compile(r"(?:exclusive|essential)-(\d+)")


def get_next_sale_number(category: discord.CategoryChannel) -> int:
    numbers = []
    for channel in category.text_channels:
        match = SALE_NAME_RE.match(channel.name)
        if match:
            numbers.append(int(match.group(1)))
    return max(numbers, default=0) + 1


# ==========================================
# SISTEMA DE TICKETS
# ==========================================

class PurchaseView(discord.ui.View):
    def __init__(self):
        # timeout=None + custom_id fixo = botões continuam funcionando após reinício
        super().__init__(timeout=None)

    async def create_ticket(self, interaction: discord.Interaction, product_id: str):
        # Defer primeiro para não estourar o limite de 3s do Discord
        await interaction.response.defer(ephemeral=True)

        product = PRODUCTS[product_id]
        guild = interaction.guild
        member = interaction.user

        if guild is None:
            await interaction.followup.send("Este comando só funciona em servidores.", ephemeral=True)
            return

        category = guild.get_channel(TICKET_CATEGORY_ID)
        if not isinstance(category, discord.CategoryChannel):
            await interaction.followup.send("Categoria de tickets não encontrada.", ephemeral=True)
            return

        # Impede tickets duplicados do mesmo comprador
        for channel in category.text_channels:
            if channel.topic == f"buyer:{member.id}":
                await interaction.followup.send(
                    f"Você já possui um ticket aberto: {channel.mention}",
                    ephemeral=True,
                )
                return

        number = get_next_sale_number(category)
        ticket_name = f"{product_id}-{number:04d}"

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            member: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                attach_files=True,
            ),
            guild.me: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                manage_channels=True,
            ),
        }

        if STAFF_ROLE_ID:
            staff_role = guild.get_role(STAFF_ROLE_ID)
            if staff_role:
                overwrites[staff_role] = discord.PermissionOverwrite(
                    view_channel=True,
                    send_messages=True,
                    read_message_history=True,
                )

        try:
            ticket = await guild.create_text_channel(
                name=ticket_name,
                category=category,
                overwrites=overwrites,
                topic=f"buyer:{member.id}",
            )
        except discord.Forbidden:
            await interaction.followup.send(
                "Não tenho permissão para criar canais. Verifique as permissões do bot.",
                ephemeral=True,
            )
            return

        embed = discord.Embed(
            title=f"FLICK — {product['name']}",
            description=(
                f"Welcome, {member.mention}.\n\n"
                f"**Product:** {product['name']}\n"
                f"**Price:** {product['price']}\n"
                f"**Sale ID:** `#{number:04d}`\n\n"
                "━━━━━━━━━━━━━━━━━━━━\n"
                "🇧🇷 **ATENDIMENTO**\n"
                "Nossa equipe irá atender você neste canal. "
                "Aguarde as instruções para continuar.\n\n"
                "🇺🇸 **SUPPORT**\n"
                "Our staff will assist you in this channel. "
                "Please wait for further instructions."
            ),
            color=COLOR
        )

        embed.set_footer(
            text=f"FLICK © 2026 • SALE #{number:04d}"
        )

        await ticket.send(
            content=member.mention,
            embed=embed
        )

        await interaction.followup.send(
            f"Seu ticket foi criado: {ticket.mention}",
            ephemeral=True
        )

    @discord.ui.button(
        label="FLICK EXCLUSIVE • R$ 150,00",
        style=discord.ButtonStyle.primary,
        custom_id="flick:exclusive",
    )
    async def exclusive(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.create_ticket(interaction, "exclusive")

    @discord.ui.button(
        label="FLICK ESSENTIAL • R$ 49,90",
        style=discord.ButtonStyle.secondary,
        custom_id="flick:essential",
    )
    async def essential(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.create_ticket(interaction, "essential")


# ==========================================
# BOT
# ==========================================

class FlickBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.guilds = True

        super().__init__(command_prefix="!", intents=intents)
        self.panel_initialized = False

    async def setup_hook(self):
        # Registra a view persistente antes de conectar
        self.add_view(PurchaseView())

    async def on_ready(self):
        print(f"FLICK Sales Bot conectado: {self.user}")

        if self.panel_initialized:
            return
        self.panel_initialized = True

        channel = self.get_channel(PANEL_CHANNEL_ID)
        if channel is None:
            print("ERRO: Canal do painel não encontrado. Verifique PANEL_CHANNEL_ID.")
            return

        try:
            await channel.purge(limit=None)
            await channel.send(embed=create_panel(), view=PurchaseView())
            print("Painel de vendas publicado com sucesso.")
        except discord.Forbidden:
            print("ERRO: Permissões insuficientes no canal do painel.")
        except discord.HTTPException as error:
            print(f"ERRO Discord: {error}")


# ==========================================
# EXECUÇÃO
# ==========================================

if __name__ == "__main__":
    if not TOKEN:
        raise RuntimeError("Configure a variável de ambiente DISCORD_TOKEN.")

    FlickBot().run(TOKEN)
