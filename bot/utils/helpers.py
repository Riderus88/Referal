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


def build_welcome_message(user_name: str, curator: str, referral_link: str) -> str:
    return (
        "🤝 Добро пожаловать в команду ПРАЙД! 🦁\n\n"
        "Мы рады видеть тебя в нашем сообществе! Это не просто гостевой чат — "
        "здесь люди знакомятся с современными возможностями для развития, "
        "создают дополнительный источник дохода онлайн и становятся частью "
        "сильного сообщества единомышленников.\n\n"
        "🔹 Работа по готовой системе\n"
        "🔹 Возможность начать с нуля\n"
        "🔹 Поддержка наставников и команды на каждом этапе\n"
        "🔹 Обучение и сопровождение\n"
        "🔹 Международное сообщество партнёров\n\n"
        "📌 Начни знакомство с информацией в закрепленном сообщении: "
        "➡️ https://t.me/pride_komanda/281577\n\n"
        f"👋 {user_name}, рады приветствовать!\n\n"
        f"Твой куратор: {curator}\n\n"
        "Напиши ему в личные сообщения — он ответит на все вопросы "
        "и поможет сделать первые шаги.\n"
        "━━━━━━━━━━━━━━━\n"
        f"📩 Твоя персональная ссылка для приглашения гостей:\n"
        f"<code>{referral_link}</code>\n\n"
        "Добро пожаловать в команду ПРАЙД! 🦁\n\n"
        "Пусть это знакомство станет началом новых возможностей!"
    )
