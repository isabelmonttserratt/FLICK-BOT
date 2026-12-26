
import os
import re
import discord
from discord.ext import commands

# ==========================================
# FLICK SALES BOT
# ==========================================

TOKEN = os.getenv("")

PANEL_CHANNEL_ID = 1585775261314580530
TICKET_CATEGORY_ID = 1586318058123694160

# Opcional: coloque o ID do cargo da equipe.
STAFF_ROLE_ID = 0

COLOR = 0x06245F

PRODUCTS = {
    "exclusive": {
        "name": "FLICK EXCLUSIVE",
        "price": "R$ 150,00",
        "english_price": "BRL 150.00"
    },
    "essential": {
        "name": "FLICK ESSENTIAL",
        "price": "R$ 49,90",
        "english_price": "BRL 49.90"
    }
}

intents = discord.Intents.default()
intents.guilds = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

panel_initialized = False


# ==========================================
# EMBED DO PAINEL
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

def get_next_sale_number(category):

    numbers = []

    for channel in category.text_channels:

        match = re.match(
            r"(?:exclusive|essential)-(\d+)",
            channel.name
        )

        if match:
            numbers.append(int(match.group(1)))

    return max(numbers, default=0) + 1


# ==========================================
# SISTEMA DE TICKETS
# ==========================================

class PurchaseView(discord.ui.View):

    def __init__(self):
        super().__init__(timeout=None)

    async def create_ticket(self, interaction, product_id):

        product = PRODUCTS[product_id]
        guild = interaction.guild
        member = interaction.user

        category = guild.get_channel(TICKET_CATEGORY_ID)

        if not isinstance(category, discord.CategoryChannel):
            await interaction.response.send_message(
                "Categoria de tickets não encontrada.",
                ephemeral=True
            )
            return

        # Verifica tickets existentes do comprador
        for channel in category.text_channels:

            if channel.topic == f"buyer:{member.id}":
                await interaction.response.send_message(
                    f"Você já possui um ticket aberto: {channel.mention}",
                    ephemeral=True
                )
                return

        number = get_next_sale_number(category)

        ticket_name = f"{product_id}-{number:04d}"

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(
                view_channel=False
            ),
            member: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                attach_files=True
            ),
            guild.me: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                manage_channels=True
            )
        }

        # Permissão da equipe
        if STAFF_ROLE_ID:
            staff_role = guild.get_role(STAFF_ROLE_ID)

            if staff_role:
                overwrites[staff_role] = discord.PermissionOverwrite(
                    view_channel=True,
                    send_messages=True,
                    read_message_history=True
                )

        await interaction.response.defer(ephemeral=True)

        ticket = await guild.create_text_channel(
            name=ticket_name,
            category=category,
            overwrites=overwrites,
            topic=f"buyer:{member.id}"
        )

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
        custom_id="flick:exclusive"
    )
    async def exclusive(self, interaction, button):

        await self.create_ticket(
            interaction,
            "exclusive"
        )

    @discord.ui.button(
        label="FLICK ESSENTIAL • R$ 49,90",
        style=discord.ButtonStyle.secondary,
        custom_id="flick:essential"
    )
    async def essential(self, interaction, button):

        await self.create_ticket(
            interaction,
            "essential"
        )


# ==========================================
# INICIALIZAÇÃO
# ==========================================

@bot.event
async def on_ready():

    global panel_initialized

    print(f"FLICK Sales Bot conectado: {bot.user}")

    if panel_initialized:
        return

    panel_initialized = True

    channel = bot.get_channel(PANEL_CHANNEL_ID)

    if channel is None:
        print("ERRO: Canal de vendas não encontrado.")
        return

    try:
        # Limpa mensagens anteriores
        await channel.purge(limit=None)

        # Publica o painel atualizado
        await channel.send(
            embed=create_panel(),
            view=PurchaseView()
        )

        print("Painel de vendas publicado com sucesso.")

    except discord.Forbidden:
        print("ERRO: Permissões insuficientes no canal.")

    except discord.HTTPException as error:
        print(f"ERRO Discord: {error}")


# ==========================================
# VIEW PERSISTENTE
# ==========================================

@bot.event
async def setup_hook():

    bot.add_view(PurchaseView())


# ==========================================
# EXECUÇÃO
# ==========================================

if not TOKEN:
    raise RuntimeError("Configure a variável DISCORD_TOKEN.")

bot.run(TOKEN)
