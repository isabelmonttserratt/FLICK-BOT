from __future__ import annotations

import asyncio
import io
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import TYPE_CHECKING

import discord

from config import log_channel_id, panel_channel_id, products, sale_name_pattern, staff_role_id, support_channels, ticket_category_id
from embeds import notice_embed, product_options, store_panel_embed, support_panel_embed, ticket_closed_dm_embed, ticket_closed_log_embed, ticket_display_name, ticket_embed, ticket_opened_log_embed

if TYPE_CHECKING:
    from main import c_flick_bot

ticket_topic_prefix = "flick:"
legacy_topic_prefix = "buyer:"

@dataclass
class ticket_info_t:
    buyer_id: int
    product_id: str = ""
    number: int = 0
    kind: str = "purchase"
    status: str = "open"
    claimed_by_id: int = 0
    message_id: int = 0

class c_ticket_error(Exception):
    pass

def is_staff_member(member: discord.Member) -> bool:
    if member.guild_permissions.administrator:
        return True
    if staff_role_id:
        return any(role.id == staff_role_id for role in member.roles)
    return member.guild_permissions.manage_channels

def extract_ticket_info(channel: discord.TextChannel) -> ticket_info_t | None:
    topic = channel.topic
    if not topic:
        return None
    if topic.startswith(legacy_topic_prefix):
        raw_buyer = topic[len(legacy_topic_prefix):].strip()
        if not raw_buyer.isdigit():
            return None
        info = ticket_info_t(buyer_id=int(raw_buyer))
        match = sale_name_pattern.match(channel.name)
        if match is not None:
            info.product_id = match.group(1)
            info.number = int(match.group(2))
        return info
    if not topic.startswith(ticket_topic_prefix):
        return None
    try:
        payload = json.loads(topic[len(ticket_topic_prefix):])
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    buyer_id = payload.get("buyer")
    if not isinstance(buyer_id, int):
        return None
    kind = payload.get("kind", "purchase")
    if kind not in ("purchase", "support"):
        return None
    try:
        return ticket_info_t(
            buyer_id=buyer_id,
            product_id=str(payload.get("product", "")),
            number=int(payload.get("number", 0)),
            kind=kind,
            status=str(payload.get("status", "open")),
            claimed_by_id=int(payload.get("claimed_by", 0)),
            message_id=int(payload.get("message", 0)),
        )
    except (TypeError, ValueError):
        return None

def build_ticket_topic(info: ticket_info_t) -> str:
    payload = {
        "buyer": info.buyer_id,
        "product": info.product_id,
        "number": info.number,
        "kind": info.kind,
        "status": info.status,
        "claimed_by": info.claimed_by_id,
        "message": info.message_id,
    }
    return ticket_topic_prefix + json.dumps(payload, separators=(",", ":"))

def build_ticket_name(info: ticket_info_t) -> str:
    prefix = info.product_id if info.product_id else "suporte"
    return f"{prefix}-{info.number:04d}"

class c_ticket_manager:
    def __init__(self, bot: c_flick_bot) -> None:
        self.bot = bot
        self.lock = asyncio.Lock()
        self.category_ceiling: dict[int, int] = {}
        self.purchase_view: c_purchase_view | None = None
        self.ticket_view: c_ticket_control_view | None = None
        self.support_views: dict[str, c_support_panel_view] = {}

    def setup_views(self) -> None:
        self.purchase_view = c_purchase_view(self)
        self.ticket_view = c_ticket_control_view(self)
        self.bot.add_view(self.purchase_view)
        self.bot.add_view(self.ticket_view)
        for scope in support_channels:
            view = c_support_panel_view(self, scope)
            self.support_views[scope] = view
            self.bot.add_view(view)

    def resolve_sales_category(self, guild: discord.Guild) -> discord.CategoryChannel:
        category = guild.get_channel(ticket_category_id)
        if not isinstance(category, discord.CategoryChannel):
            raise c_ticket_error("Categoria de tickets não encontrada. Verifique TICKET_CATEGORY_ID.")
        return category

    def resolve_support_category(self, guild: discord.Guild, scope: str) -> discord.CategoryChannel:
        settings = support_channels.get(scope)
        if settings is None:
            raise c_ticket_error("Tipo de suporte inválido.")
        category = guild.get_channel(settings["category_id"])
        if not isinstance(category, discord.CategoryChannel):
            raise c_ticket_error("Categoria de suporte não encontrada.")
        return category

    def resolve_ticket_category(self, guild: discord.Guild, kind: str, product_id: str) -> discord.CategoryChannel:
        if kind == "purchase":
            return self.resolve_sales_category(guild)
        return self.resolve_support_category(guild, product_id or "general")

    def resolve_staff_role(self, guild: discord.Guild) -> discord.Role | None:
        if not staff_role_id:
            return None
        return guild.get_role(staff_role_id)

    def resolve_log_channel(self, guild: discord.Guild) -> discord.TextChannel | None:
        if not log_channel_id:
            return None
        channel = guild.get_channel(log_channel_id)
        if not isinstance(channel, discord.TextChannel):
            return None
        return channel

    def open_tickets(self, category: discord.CategoryChannel) -> list[tuple[discord.TextChannel, ticket_info_t]]:
        tickets = []
        for channel in category.text_channels:
            info = extract_ticket_info(channel)
            if info is not None:
                tickets.append((channel, info))
        tickets.sort(key=lambda entry: entry[1].number)
        return tickets

    def ticket_category_ids(self) -> list[int]:
        category_ids = [ticket_category_id]
        for settings in support_channels.values():
            category_id = settings["category_id"]
            if category_id not in category_ids:
                category_ids.append(category_id)
        return category_ids

    def all_open_tickets(self, guild: discord.Guild) -> list[tuple[discord.TextChannel, ticket_info_t]]:
        tickets = []
        for category_id in self.ticket_category_ids():
            category = guild.get_channel(category_id)
            if not isinstance(category, discord.CategoryChannel):
                continue
            tickets.extend(self.open_tickets(category))
        tickets.sort(key=lambda entry: (entry[1].kind, entry[1].product_id, entry[1].number))
        return tickets

    def find_user_ticket(self, category: discord.CategoryChannel, user_id: int, kind: str, product_id: str) -> discord.TextChannel | None:
        for channel in category.text_channels:
            info = extract_ticket_info(channel)
            if info is None or info.buyer_id != user_id or info.kind != kind:
                continue
            if kind == "support" and info.product_id != product_id:
                continue
            return channel
        return None

    def require_text_channel(self, channel: object) -> discord.TextChannel:
        if not isinstance(channel, discord.TextChannel):
            raise c_ticket_error("Este canal não é um ticket FLICK.")
        return channel

    def require_ticket(self, channel: discord.TextChannel) -> ticket_info_t:
        info = extract_ticket_info(channel)
        if info is None:
            raise c_ticket_error("Este canal não é um ticket FLICK.")
        return info

    def next_ticket_number(self, category: discord.CategoryChannel) -> int:
        numbers = [info.number for _, info in self.open_tickets(category) if info.number > 0]
        return max(max(numbers, default=0), self.category_ceiling.get(category.id, 0)) + 1

    def build_overwrites(self, guild: discord.Guild, member: discord.Member) -> dict[discord.abc.Snowflake, discord.PermissionOverwrite]:
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            member: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, attach_files=True, embed_links=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, attach_files=True, embed_links=True, manage_channels=True, manage_messages=True),
        }
        staff_role = self.resolve_staff_role(guild)
        if staff_role is not None:
            overwrites[staff_role] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, attach_files=True, embed_links=True, manage_messages=True)
        return overwrites

    async def open_ticket(self, guild: discord.Guild, member: discord.Member, product_id: str, kind: str = "purchase") -> tuple[discord.TextChannel, ticket_info_t]:
        if kind not in ("purchase", "support"):
            raise c_ticket_error("Tipo de ticket inválido.")
        if kind == "purchase" and product_id not in products:
            raise c_ticket_error("Plano inválido. Selecione uma opção do painel.")
        if kind == "support" and product_id and product_id not in products:
            raise c_ticket_error("Plano de suporte inválido.")
        category = self.resolve_ticket_category(guild, kind, product_id)
        async with self.lock:
            existing = self.find_user_ticket(category, member.id, kind, product_id)
            if existing is not None:
                raise c_ticket_error(f"Você já possui um ticket aberto: {existing.mention}")
            number = self.next_ticket_number(category)
            info = ticket_info_t(buyer_id=member.id, product_id=product_id, number=number, kind=kind)
            try:
                channel = await guild.create_text_channel(name=build_ticket_name(info), category=category, overwrites=self.build_overwrites(guild, member), topic=build_ticket_topic(info))
            except discord.Forbidden as error:
                raise c_ticket_error("Não tenho permissão para criar canais. Verifique as permissões do bot.") from error
            except discord.HTTPException as error:
                raise c_ticket_error("Não foi possível criar o canal do ticket. Tente novamente.") from error
            self.category_ceiling[category.id] = number
            staff_role = self.resolve_staff_role(guild)
            mentions = member.mention if staff_role is None else f"{member.mention} {staff_role.mention}"
            try:
                message = await channel.send(content=mentions, embed=ticket_embed(info), view=self.ticket_view)
            except discord.HTTPException as error:
                try:
                    await channel.delete(reason="Falha ao iniciar o ticket")
                except discord.HTTPException:
                    pass
                raise c_ticket_error("Não foi possível enviar a mensagem inicial do ticket.") from error
            info.message_id = message.id
            try:
                await channel.edit(topic=build_ticket_topic(info))
            except discord.HTTPException:
                pass
            try:
                await message.pin(reason="Ticket FLICK")
            except discord.HTTPException:
                pass
        await self.send_log(guild, ticket_opened_log_embed(info, channel))
        return channel, info

    async def claim_ticket(self, channel: object, member: discord.Member) -> ticket_info_t:
        ticket_channel = self.require_text_channel(channel)
        info = self.require_ticket(ticket_channel)
        if not is_staff_member(member):
            raise c_ticket_error("Apenas a equipe pode assumir este ticket.")
        if info.claimed_by_id == member.id:
            raise c_ticket_error("Você já assumiu este ticket.")
        if info.claimed_by_id:
            raise c_ticket_error(f"Este ticket já foi assumido por <@{info.claimed_by_id}>.")
        info.status = "claimed"
        info.claimed_by_id = member.id
        try:
            await ticket_channel.edit(topic=build_ticket_topic(info))
        except discord.HTTPException as error:
            raise c_ticket_error("Não foi possível atualizar o ticket. Verifique as permissões do bot.") from error
        await self.refresh_ticket_message(ticket_channel, info)
        await ticket_channel.send(embed=notice_embed("success", "Atendimento assumido", f"{member.mention} assumiu este atendimento."))
        return info

    async def refresh_ticket_message(self, channel: discord.TextChannel, info: ticket_info_t) -> None:
        if not info.message_id:
            return
        try:
            message = await channel.fetch_message(info.message_id)
            await message.edit(embed=ticket_embed(info))
        except discord.HTTPException:
            return

    async def close_ticket(self, channel: object, actor: discord.Member) -> ticket_info_t:
        ticket_channel = self.require_text_channel(channel)
        info = self.require_ticket(ticket_channel)
        if actor.id != info.buyer_id and not is_staff_member(actor):
            raise c_ticket_error("Apenas o cliente ou a equipe podem fechar este ticket.")
        buyer = await self.resolve_buyer(ticket_channel.guild, info.buyer_id)
        log_channel = self.resolve_log_channel(ticket_channel.guild)
        if log_channel is not None:
            transcript = await self.build_transcript(ticket_channel, info, actor, buyer)
            file = discord.File(io.BytesIO(transcript.encode("utf-8")), filename=f"transcript-{ticket_channel.name}.txt")
            try:
                await log_channel.send(embed=ticket_closed_log_embed(info, ticket_channel.name, actor), file=file)
            except discord.HTTPException as error:
                raise c_ticket_error("Não foi possível salvar o transcript no canal de logs. Verifique as permissões do bot.") from error
        if buyer is not None:
            try:
                await buyer.send(embed=ticket_closed_dm_embed(info))
            except discord.HTTPException:
                pass
        try:
            await ticket_channel.delete(reason=f"Ticket fechado por {actor}")
        except discord.Forbidden as error:
            raise c_ticket_error("Não tenho permissão para excluir o canal do ticket.") from error
        except discord.HTTPException as error:
            raise c_ticket_error("Não foi possível excluir o canal do ticket. Tente novamente.") from error
        return info

    async def resolve_buyer(self, guild: discord.Guild, buyer_id: int) -> discord.Member | discord.User | None:
        member = guild.get_member(buyer_id)
        if member is not None:
            return member
        try:
            return await self.bot.fetch_user(buyer_id)
        except discord.HTTPException:
            return None

    async def build_transcript(self, channel: discord.TextChannel, info: ticket_info_t, actor: discord.Member, buyer: discord.Member | discord.User | None) -> str:
        buyer_label = f"{buyer} ({info.buyer_id})" if buyer is not None else str(info.buyer_id)
        claimed_label = str(info.claimed_by_id) if info.claimed_by_id else "Não assumido"
        closed_at = datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M:%S UTC")
        order = f"#{info.number:04d}" if info.number else "—"
        type_line = f"Tipo: {ticket_display_name(info)}" if info.kind == "support" else f"Plano: {ticket_display_name(info)}"
        lines = [
            "FLICK - TRANSCRIPT DE ATENDIMENTO",
            "=" * 40,
            f"Ticket: #{channel.name}",
            f"Pedido: {order}",
            type_line,
            f"Cliente: {buyer_label}",
            f"Assumido por: {claimed_label}",
            f"Fechado por: {actor} ({actor.id})",
            f"Data: {closed_at}",
            "",
            "MENSAGENS",
            "=" * 40,
        ]
        try:
            async for message in channel.history(limit=1000, oldest_first=True):
                timestamp = message.created_at.strftime("%d/%m/%Y %H:%M:%S")
                content = message.content or "[sem texto]"
                lines.append(f"[{timestamp}] {message.author} ({message.author.id}): {content}")
                for attachment in message.attachments:
                    lines.append(f"    Anexo: {attachment.filename} - {attachment.url}")
        except discord.HTTPException as error:
            raise c_ticket_error("Não foi possível ler o histórico do ticket para gerar o transcript.") from error
        return "\n".join(lines)

    async def send_log(self, guild: discord.Guild, embed: discord.Embed) -> None:
        channel = self.resolve_log_channel(guild)
        if channel is None:
            return
        try:
            await channel.send(embed=embed)
        except discord.HTTPException:
            pass

    def panel_targets(self) -> list[tuple[str, int, discord.Embed, discord.ui.View | None]]:
        targets = [("Vendas", panel_channel_id, store_panel_embed(), self.purchase_view)]
        for scope, settings in support_channels.items():
            targets.append((settings["label"], settings["channel_id"], support_panel_embed(scope), self.support_views.get(scope)))
        return targets

    async def publish_all_panels(self, guild: discord.Guild) -> tuple[list[tuple[str, discord.TextChannel]], list[tuple[str, str]]]:
        published = []
        failures = []
        for label, channel_id, embed, view in self.panel_targets():
            channel = guild.get_channel(channel_id)
            if not isinstance(channel, discord.TextChannel):
                failures.append((label, f"canal {channel_id} não encontrado"))
                continue
            if view is None:
                failures.append((label, "view do painel não registrada"))
                continue
            try:
                await channel.purge(limit=None)
                await channel.send(embed=embed, view=view)
            except discord.Forbidden:
                failures.append((label, f"sem permissão no canal {channel.mention}"))
                continue
            except discord.HTTPException as error:
                failures.append((label, f"erro do Discord: {error}"))
                continue
            published.append((label, channel))
        return published, failures

async def open_ticket_interaction(manager: c_ticket_manager, interaction: discord.Interaction, product_id: str, kind: str) -> None:
    await interaction.response.defer(ephemeral=True)
    if interaction.guild is None or not isinstance(interaction.user, discord.Member):
        await interaction.followup.send(embed=notice_embed("error", "Servidor necessário", "Este atendimento só está disponível dentro do servidor."), ephemeral=True)
        return
    try:
        ticket, info = await manager.open_ticket(interaction.guild, interaction.user, product_id, kind)
    except c_ticket_error as error:
        await interaction.followup.send(embed=notice_embed("warning", "Atenção", str(error)), ephemeral=True)
        return
    prefix = "Seu ticket de suporte" if info.kind == "support" else "Seu atendimento"
    await interaction.followup.send(embed=notice_embed("success", "Ticket aberto", f"{prefix} **#{info.number:04d}** foi criado: {ticket.mention}"), ephemeral=True)

class c_purchase_view(discord.ui.View):
    def __init__(self, manager: c_ticket_manager) -> None:
        super().__init__(timeout=None)
        self.manager = manager

    @discord.ui.select(placeholder="Escolha seu plano...", custom_id="flick:plans", min_values=1, max_values=1, options=product_options())
    async def plan_select(self, interaction: discord.Interaction, select: discord.ui.Select) -> None:
        await open_ticket_interaction(self.manager, interaction, select.values[0], "purchase")

class c_support_panel_view(discord.ui.View):
    def __init__(self, manager: c_ticket_manager, scope: str) -> None:
        super().__init__(timeout=None)
        self.manager = manager
        self.scope = scope
        button = discord.ui.Button(label="Abrir ticket", style=discord.ButtonStyle.primary, custom_id=f"flick:support:{scope}")
        button.callback = self.open_support_ticket
        self.add_item(button)

    async def open_support_ticket(self, interaction: discord.Interaction) -> None:
        product_id = support_channels[self.scope]["product_id"]
        await open_ticket_interaction(self.manager, interaction, product_id, "support")

class c_ticket_control_view(discord.ui.View):
    def __init__(self, manager: c_ticket_manager) -> None:
        super().__init__(timeout=None)
        self.manager = manager

    @discord.ui.button(label="Assumir", style=discord.ButtonStyle.primary, custom_id="flick:ticket:claim")
    async def claim(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        await interaction.response.defer(ephemeral=True)
        try:
            if not isinstance(interaction.user, discord.Member):
                raise c_ticket_error("Este atendimento só está disponível dentro do servidor.")
            info = await self.manager.claim_ticket(interaction.channel, interaction.user)
        except c_ticket_error as error:
            await interaction.followup.send(embed=notice_embed("warning", "Atenção", str(error)), ephemeral=True)
            return
        await interaction.followup.send(embed=notice_embed("success", "Ticket assumido", f"Você assumiu o ticket **#{info.number:04d}**." if info.number else "Você assumiu este ticket."), ephemeral=True)

    @discord.ui.button(label="Fechar ticket", style=discord.ButtonStyle.danger, custom_id="flick:ticket:close")
    async def close(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        try:
            if not isinstance(interaction.user, discord.Member):
                raise c_ticket_error("Este atendimento só está disponível dentro do servidor.")
            channel = self.manager.require_text_channel(interaction.channel)
            info = self.manager.require_ticket(channel)
            if interaction.user.id != info.buyer_id and not is_staff_member(interaction.user):
                raise c_ticket_error("Apenas o cliente ou a equipe podem fechar este ticket.")
        except c_ticket_error as error:
            await interaction.response.send_message(embed=notice_embed("warning", "Atenção", str(error)), ephemeral=True)
            return
        confirm_view = c_close_confirm_view(self.manager, channel, interaction.user)
        await interaction.response.send_message(embed=notice_embed("warning", "Fechar atendimento", "Tem certeza que deseja encerrar este ticket? O canal será excluído e o histórico será salvo."), view=confirm_view, ephemeral=True)

class c_close_confirm_view(discord.ui.View):
    def __init__(self, manager: c_ticket_manager, channel: discord.TextChannel, actor: discord.Member) -> None:
        super().__init__(timeout=60)
        self.manager = manager
        self.channel = channel
        self.actor = actor

    @discord.ui.button(label="Confirmar", style=discord.ButtonStyle.danger)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        await interaction.response.defer(ephemeral=True)
        try:
            await self.manager.close_ticket(self.channel, self.actor)
        except c_ticket_error as error:
            await interaction.followup.send(embed=notice_embed("error", "Não foi possível fechar", str(error)), ephemeral=True)
            return

    @discord.ui.button(label="Cancelar", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        await interaction.response.edit_message(embed=notice_embed("info", "Fechamento cancelado", "Nenhuma alteração foi feita no ticket."), view=None)
