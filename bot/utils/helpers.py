STATUS_EMOJI = {
    "in_group": "✅ в группе",
    "left": "❌ покинул",
    "pending": "⏳ ожидает подтверждения",
}


def status_label(status: str) -> str:
    return STATUS_EMOJI.get(status, "⏳ ожидает подтверждения")


def build_referral_link(bot_username: str, referral_code: str) -> str:
    return f"https://t.me/{bot_username}?start=ref_{referral_code}"


def share_url(referral_link: str, text: str = "Присоединяйся!") -> str:
    from urllib.parse import quote

    return f"https://t.me/share/url?url={quote(referral_link)}&text={quote(text)}"


def format_number(n: int) -> str:
    return f"{n:,}".replace(",", " ")
