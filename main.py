import asyncio
import io
import os
import re
import time

import discord
from discord.ext import commands

# ==========================================
# FLICK SALES BOT
# ==========================================

TOKEN = os.getenv("DISCORD_TOKEN")

PANEL_CHANNEL_ID = int(os.getenv("PANEL_CHANNEL_ID", "1585775261314580530"))
TICKET_CATEGORY_ID = int(os.getenv("TICKET_CATEGORY_ID", "1586318058123694160"))

# Canal que recebe as transcrições dos tickets encerrados (0 = desativado)
LOG_CHANNEL_ID = int(os.getenv("LOG_CHANNEL_ID", "0"))

# Cargo de moderador (0 = desativado: só o dono e o bot acessam os tickets)
MOD_ROLE_ID = int(os.getenv("MOD_ROLE_ID", "0"))

COLOR = 0x06245F
FOOTER = "FLICK • Secure Purchase System"
CALL_COOLDOWN = 120  # segundos entre chamadas ao ADM no mesmo ticket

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

BUYER_RE = re.compile(r"buyer:(\d+)")
SALE_NAME_RE = re.compile(r"(?:exclusive|essential)-(\d+)")
last_admin_call: dict[int, float] = {}


# ==========================================
# HELPERS
# ==========================================

def ticket_embed(title: str, description: str) -> discord.Embed:
    embed = discord.Embed(title=title, description=description, color=COLOR)
    embed.set_footer(text=FOOTER)
    return embed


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


def get_buyer_id(channel: discord.TextChannel) -> int | None:
    match = BUYER_RE.search(channel.topic or "")
    return int(match.group(1)) if match else None


def is_ticket(channel) -> bool:
    return isinstance(channel, discord.TextChannel) and get_buyer_id(channel) is not None


def is_staff(member: discord.Member) -> bool:
    if member.guild.owner_id == member.id:
        return True
    return bool(MOD_ROLE_ID) and any(role.id == MOD_ROLE_ID for role in member.roles)


def staff_mentions(guild: discord.Guild) -> str:
    parts = [f"<@{guild.owner_id}>"]
    if MOD_ROLE_ID:
        parts.append(f"<@&{MOD_ROLE_ID}>")
    return " ".join(parts)


def get_next_sale_number(category: discord.CategoryChannel) -> int:
    numbers = []
    for channel in category.text_channels:
        match = SALE_NAME_RE.match(channel.name)
        if match:
            numbers.append(int(match.group(1)))
    return max(numbers, default=0) + 1


async def build_transcript(channel: discord.TextChannel) -> str:
    lines = []
    async for msg in channel.history(limit=1000, oldest_first=True):
        when = msg.created_at.strftime("%d/%m/%Y %H:%M")
        content = msg.content or ""
        if msg.attachments:
            content += " " + " ".join(a.url for a in msg.attachments)
        lines.append(f"[{when}] {msg.author} : {content}")
    return "\n".join(lines) or "(sem mensagens)"


async def close_ticket(interaction: discord.Interaction, closer: discord.Member):
    channel = interaction.channel

    if LOG_CHANNEL_ID:
        log_channel = interaction.guild.get_channel(LOG_CHANNEL_ID)
        if log_channel:
            transcript = await build_transcript(channel)
            file = discord.File(
                io.BytesIO(transcript.encode("utf-8")),
                filename=f"{channel.name}.txt",
            )
            await log_channel.send(
                embed=ticket_embed(
                    "Ticket encerrado",
                    f"Canal: `{channel.name}`\nEncerrado por: {closer.mention}",
                ),
                file=file,
            )

    await channel.send(
        embed=ticket_embed(
            "Ticket encerrado",
            f"Encerrado por {closer.mention}. O canal será apagado em 10 segundos.",
        )
    )
    await asyncio.sleep(10)
    await channel.delete(reason=f"Ticket encerrado por {closer}")


# ==========================================
# PAINEL DE VENDAS
# ==========================================

class PurchaseView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    async def create_ticket(self, interaction: discord.Interaction, product_id: str):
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

        for channel in category.text_channels:
            if get_buyer_id(channel) == member.id:
                await interaction.followup.send(
                    f"Você já possui um ticket aberto: {channel.mention}",
                    ephemeral=True,
                )
                return

        number = get_next_sale_number(category)
        ticket_name = f"{product_id}-{number:04d}"

        # Acesso: somente o comprador, o bot e o dono (que vê tudo por ser dono).
        # O cargo de moderador entra só se MOD_ROLE_ID estiver configurado.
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

        if MOD_ROLE_ID:
            mod_role = guild.get_role(MOD_ROLE_ID)
            if mod_role:
                overwrites[mod_role] = discord.PermissionOverwrite(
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

    @discord.ui.select(
        placeholder="Escolha seu plano...",
        custom_id="flick:plans",
        min_values=1,
        max_values=1,
        options=[
            discord.SelectOption(label="FLICK EXCLUSIVE • R$ 150,00", value="exclusive"),
            discord.SelectOption(label="FLICK ESSENTIAL • R$ 49,90", value="essential"),
        ],
    )
    async def plans(self, interaction: discord.Interaction, select: discord.ui.Select):
        await self.create_ticket(interaction, select.values[0])


# ==========================================
# CONTROLES DENTRO DO TICKET
# ==========================================

class AddMemberModal(discord.ui.Modal, title="Adicionar membro ao ticket"):
    member_id = discord.ui.TextInput(
        label="ID do usuário",
        placeholder="Ex.: 123456789012345678",
        max_length=20,
    )

    async def on_submit(self, interaction: discord.Interaction):
        try:
            user_id = int(self.member_id.value.strip())
        except ValueError:
            await interaction.response.send_message("ID inválido.", ephemeral=True)
            return

        member = interaction.guild.get_member(user_id)
        if member is None:
            try:
                member = await interaction.guild.fetch_member(user_id)
            except discord.NotFound:
                await interaction.response.send_message(
                    "Usuário não encontrado neste servidor.", ephemeral=True
                )
                return

        await interaction.channel.set_permissions(
            member,
            view_channel=True,
            send_messages=True,
            read_message_history=True,
            attach_files=True,
        )
        await interaction.response.send_message(
            embed=ticket_embed("Membro adicionado", f"{member.mention} foi adicionado ao ticket.")
        )


class ConfirmCloseView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=60)

    @discord.ui.button(label="Confirmar encerramento", style=discord.ButtonStyle.danger)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not is_staff(interaction.user):
            await interaction.response.send_message("Apenas a equipe pode encerrar tickets.", ephemeral=True)
            return
        await interaction.response.edit_message(content="Encerrando ticket...", view=None)
        await close_ticket(interaction, interaction.user)

    @discord.ui.button(label="Cancelar", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.edit_message(content="Encerramento cancelado.", view=None)


class TicketView(discord.ui.View):
    def __init__(self):
        # timeout=None + custom_id fixo = botões funcionam após reinício
        super().__init__(timeout=None)

    async def _check_ticket(self, interaction: discord.Interaction) -> bool:
        if not is_ticket(interaction.channel):
            await interaction.response.send_message(
                "Este botão só funciona dentro de um ticket.", ephemeral=True
            )
            return False
        return True

    async def _check_staff(self, interaction: discord.Interaction) -> bool:
        if not await self._check_ticket(interaction):
            return False
        if not is_staff(interaction.user):
            await interaction.response.send_message(
                "Apenas a equipe pode usar este botão.", ephemeral=True
            )
            return False
        return True

    # ----- Cliente -----

    @discord.ui.button(
        label="Chamar ADM",
        style=discord.ButtonStyle.success,
        custom_id="flick:t:call",
        row=0,
    )
    async def call_admin(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._check_ticket(interaction):
            return

        now = time.monotonic()
        last = last_admin_call.get(interaction.channel.id)
        if last is not None and now - last < CALL_COOLDOWN:
            wait = int(CALL_COOLDOWN - (now - last))
            await interaction.response.send_message(
                f"Aguarde {wait}s para chamar o ADM novamente.", ephemeral=True
            )
            return

        last_admin_call[interaction.channel.id] = now
        await interaction.response.send_message(
            content=staff_mentions(interaction.guild),
            embed=ticket_embed(
                "Atendimento solicitado",
                f"{interaction.user.mention} está chamando o ADM.",
            ),
        )

    @discord.ui.button(
        label="Pedir fechamento",
        style=discord.ButtonStyle.secondary,
        custom_id="flick:t:request_close",
        row=0,
    )
    async def request_close(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._check_ticket(interaction):
            return

        await interaction.response.send_message(
            content=staff_mentions(interaction.guild),
            embed=ticket_embed(
                "Fechamento solicitado",
                f"{interaction.user.mention} pediu o fechamento deste ticket.",
            ),
        )

    # ----- Equipe -----

    @discord.ui.button(
        label="Assumir atendimento",
        style=discord.ButtonStyle.primary,
        custom_id="flick:t:claim",
        row=1,
    )
    async def claim(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._check_staff(interaction):
            return

        buyer_id = get_buyer_id(interaction.channel)
        await interaction.channel.edit(topic=f"buyer:{buyer_id};claimed:{interaction.user.id}")
        await interaction.response.send_message(
            embed=ticket_embed(
                "Atendimento assumido",
                f"{interaction.user.mention} está cuidando deste ticket.",
            )
        )

    @discord.ui.button(
        label="Adicionar membro",
        style=discord.ButtonStyle.secondary,
        custom_id="flick:t:add",
        row=1,
    )
    async def add_member(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._check_staff(interaction):
            return
        await interaction.response.send_modal(AddMemberModal())

    @discord.ui.button(
        label="Encerrar ticket",
        style=discord.ButtonStyle.danger,
        custom_id="flick:t:close",
        row=1,
    )
    async def close(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._check_staff(interaction):
            return
        await interaction.response.send_message(
            "Tem certeza que deseja encerrar este ticket? O canal será apagado.",
            view=ConfirmCloseView(),
            ephemeral=True,
        )


# ==========================================
# BOT
# ==========================================

class FlickBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.guilds = True
        intents.messages = True
        intents.message_content = True  # necessário para a transcrição

        super().__init__(command_prefix="!", intents=intents)
        self.panel_initialized = False

    async def setup_hook(self):
        self.add_view(PurchaseView())
        self.add_view(TicketView())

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
