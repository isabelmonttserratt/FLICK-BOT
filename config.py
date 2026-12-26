import os
import re

from dotenv import load_dotenv

load_dotenv()

def read_integer(name: str, default: int = 0) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default

def read_boolean(name: str, default: bool = False) -> bool:
    raw = os.getenv(name, "").strip().lower()
    if not raw:
        return default
    return raw in ("1", "true", "yes", "on")

token = os.getenv("DISCORD_TOKEN", "").strip()
panel_channel_id = read_integer("PANEL_CHANNEL_ID", 1585775261314580530)
ticket_category_id = read_integer("TICKET_CATEGORY_ID", 1586318058123694160)
staff_role_id = read_integer("STAFF_ROLE_ID", 0)
log_channel_id = read_integer("LOG_CHANNEL_ID", 0)
message_content_intent = read_boolean("MESSAGE_CONTENT_INTENT", False)

footer_text = "FLICK • Secure Purchase System"

color_brand = 0x06245F
color_success = 0x2ECC71
color_warning = 0xE6A23C
color_danger = 0xED4245
color_neutral = 0x4F545C

products = {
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

fallback_product = {
    "name": "FLICK",
    "price": "—",
    "english_price": "",
}

support_channels = {
    "general": {
        "label": "Suporte geral",
        "channel_id": 1585775179232182416,
        "category_id": 1586346392639635506,
        "product_id": "",
        "title": "FLICK — SUPORTE",
        "description": "Precisa de ajuda? Abra um ticket de suporte e fale com a nossa equipe.",
    },
    "exclusive": {
        "label": "Suporte Exclusive",
        "channel_id": 1585779314530451586,
        "category_id": 1586345937679425547,
        "product_id": "exclusive",
        "title": "FLICK — SUPORTE EXCLUSIVE",
        "description": "Atendimento de suporte para clientes do plano FLICK EXCLUSIVE. Abra um ticket para falar com a nossa equipe.",
    },
    "essential": {
        "label": "Suporte Essential",
        "channel_id": 1585779276953821214,
        "category_id": 1586345937679425547,
        "product_id": "essential",
        "title": "FLICK — SUPORTE ESSENTIAL",
        "description": "Atendimento de suporte para clientes do plano FLICK ESSENTIAL. Abra um ticket para falar com a nossa equipe.",
    },
}

sale_name_pattern = re.compile(r"(exclusive|essential)-(\d+)")

def resolve_product(product_id: str) -> dict:
    return products.get(product_id, fallback_product)
