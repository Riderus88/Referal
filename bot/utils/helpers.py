from urllib.parse import quote

from aiogram.types import Chat, Message
from aiogram.types import MessageOriginChannel, MessageOriginChat

STATUS_EMOJI = {
    "in_group": "✅ в группе",
    "left": "❌ покинул",
    "pending": "⏳ ожидает подтверждения",
}


def get_forward_source_chat(message: Message) -> Chat | None:
    """Чат источника пересланного сообщения (Bot API 7+ и legacy)."""
    origin = message.forward_origin
    if isinstance(origin, MessageOriginChannel):
        return origin.chat
    if isinstance(origin, MessageOriginChat):
        return origin.sender_chat
    if message.forward_from_chat:
        return message.forward_from_chat
    return None


def get_shared_chat_id(message: Message) -> int | None:
    if message.chat_shared:
        return message.chat_shared.chat_id
    return None


def status_label(status: str) -> str:
    return STATUS_EMOJI.get(status, "⏳ ожидает подтверждения")


def build_referral_link(bot_username: str, referral_code: str) -> str:
    return f"https://t.me/{bot_username}?start=ref_{referral_code}"


def share_url(referral_link: str, text: str = "Присоединяйся!") -> str:
    return f"https://t.me/share/url?url={quote(referral_link)}&text={quote(text)}"


def format_number(n: int) -> str:
    return f"{n:,}".replace(",", " ")
