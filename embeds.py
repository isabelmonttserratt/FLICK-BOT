from __future__ import annotations

from typing import TYPE_CHECKING

import discord

from config import color_brand, color_danger, color_neutral, color_success, color_warning, footer_text, products, resolve_product, support_channels

if TYPE_CHECKING:
    from tickets import ticket_info_t

notice_colors = {
    "success": color_success,
    "warning": color_warning,
    "error": color_danger,
    "info": color_brand,
}

def product_options() -> list[discord.SelectOption]:
    options = []
    for product_id, product in products.items():
        options.append(discord.SelectOption(label=f"{product['name']} — {product['price']}", value=product_id))
    return options

def notice_embed(kind: str, title: str, description: str) -> discord.Embed:
    embed = discord.Embed(title=title, description=description, color=notice_colors.get(kind, color_brand))
    embed.set_footer(text=footer_text)
    return embed

def store_panel_embed() -> discord.Embed:
    embed = discord.Embed(
        title="FLICK — OFFICIAL STORE",
        description="Atendimento privado e direto com a equipe.\nSelecione um plano no menu abaixo para abrir seu ticket de compra.",
        color=color_brand,
    )
    for product in products.values():
        embed.add_field(name=product["name"], value=f"**{product['price']}**\n{product['english_price']}", inline=True)
    embed.add_field(name="Pagamento", value="Combinado diretamente com a equipe.\nNão aceitamos cartão de crédito.", inline=False)
    embed.set_footer(text=footer_text)
    return embed

def support_panel_embed(scope: str) -> discord.Embed:
    settings = support_channels[scope]
    embed = discord.Embed(title=settings["title"], description=settings["description"], color=color_brand)
    embed.set_footer(text=footer_text)
    return embed

def ticket_display_name(info: ticket_info_t) -> str:
    if info.kind != "support":
        return resolve_product(info.product_id)["name"]
    product = products.get(info.product_id)
    if product is None:
        return "Suporte"
    return f"Suporte {product['name']}"

def ticket_embed(info: ticket_info_t) -> discord.Embed:
    order = f"#{info.number:04d}" if info.number else "—"
    status = f"Assumido por <@{info.claimed_by_id}>" if info.claimed_by_id else "Aguardando atendimento"
    if info.kind == "support":
        embed = discord.Embed(
            title=ticket_display_name(info),
            description=f"Olá <@{info.buyer_id}>, seu ticket de suporte foi aberto.\n\nDescreva sua dúvida ou problema e aguarde o atendimento da nossa equipe.",
            color=color_brand,
        )
        embed.add_field(name="Cliente", value=f"<@{info.buyer_id}>", inline=True)
        embed.add_field(name="Pedido", value=order, inline=True)
        embed.add_field(name="Status", value=status, inline=False)
        embed.set_footer(text=f"FLICK © 2026 • SUPPORT #{info.number:04d}" if info.number else footer_text)
        return embed
    product = resolve_product(info.product_id)
    embed = discord.Embed(
        title=product["name"],
        description=f"Olá <@{info.buyer_id}>, seu ticket foi aberto.\n\nAguarde o atendimento da nossa equipe neste canal.",
        color=color_brand,
    )
    embed.add_field(name="Cliente", value=f"<@{info.buyer_id}>", inline=True)
    embed.add_field(name="Valor", value=product["price"], inline=True)
    embed.add_field(name="Pedido", value=order, inline=True)
    embed.add_field(name="Pagamento", value="Combinado diretamente com a equipe. Não aceitamos cartão de crédito.", inline=False)
    embed.add_field(name="Status", value=status, inline=False)
    embed.set_footer(text=f"FLICK © 2026 • SALE #{info.number:04d}" if info.number else footer_text)
    return embed

def ticket_opened_log_embed(info: ticket_info_t, channel: discord.TextChannel) -> discord.Embed:
    order = f"#{info.number:04d}" if info.number else "—"
    embed = discord.Embed(title="Ticket aberto", description=f"{channel.mention} — {ticket_display_name(info)}", color=color_brand)
    embed.add_field(name="Cliente", value=f"<@{info.buyer_id}>", inline=True)
    embed.add_field(name="Pedido", value=order, inline=True)
    if info.kind == "support":
        embed.add_field(name="Tipo", value="Suporte", inline=True)
    else:
        embed.add_field(name="Valor", value=resolve_product(info.product_id)["price"], inline=True)
    embed.set_footer(text=footer_text)
    return embed

def ticket_closed_log_embed(info: ticket_info_t, channel_name: str, actor: discord.Member) -> discord.Embed:
    order = f"#{info.number:04d}" if info.number else "—"
    embed = discord.Embed(title="Ticket encerrado", description=f"#{channel_name} — {ticket_display_name(info)}", color=color_neutral)
    embed.add_field(name="Cliente", value=f"<@{info.buyer_id}>", inline=True)
    embed.add_field(name="Pedido", value=order, inline=True)
    embed.add_field(name="Fechado por", value=actor.mention, inline=True)
    embed.set_footer(text=footer_text)
    return embed

def ticket_closed_dm_embed(info: ticket_info_t) -> discord.Embed:
    if info.kind == "support":
        if info.number:
            description = f"Seu atendimento de suporte **#{info.number:04d}** foi encerrado.\n\nObrigado por entrar em contato com a FLICK."
        else:
            description = "Seu atendimento de suporte foi encerrado.\n\nObrigado por entrar em contato com a FLICK."
        embed = discord.Embed(title="Atendimento encerrado", description=description, color=color_brand)
        embed.set_footer(text=footer_text)
        return embed
    product = resolve_product(info.product_id)
    if info.number:
        description = f"Seu atendimento **#{info.number:04d}** referente ao plano **{product['name']}** foi encerrado.\n\nObrigado por escolher a FLICK."
    else:
        description = f"Seu atendimento referente ao plano **{product['name']}** foi encerrado.\n\nObrigado por escolher a FLICK."
    embed = discord.Embed(title="Atendimento encerrado", description=description, color=color_brand)
    embed.set_footer(text=footer_text)
    return embed

def tickets_overview_embed(entries: list[tuple[discord.TextChannel, ticket_info_t]]) -> discord.Embed:
    if not entries:
        return notice_embed("info", "Tickets abertos", "Nenhum ticket aberto no momento.")
    limit = 25
    lines = []
    for channel, info in entries[:limit]:
        order = f"#{info.number:04d}" if info.number else "—"
        status = f"assumido por <@{info.claimed_by_id}>" if info.claimed_by_id else "aguardando atendimento"
        lines.append(f"**{order}** — {ticket_display_name(info)} — {channel.mention}\nCliente: <@{info.buyer_id}> | Status: {status}")
    embed = discord.Embed(title="Tickets abertos", description="\n\n".join(lines), color=color_brand)
    total = len(entries)
    if total > limit:
        embed.set_footer(text=f"Exibindo {limit} de {total} tickets abertos.")
    else:
        embed.set_footer(text=f"{total} ticket(s) aberto(s).")
    return embed
