from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
import os

load_dotenv()


@dataclass(frozen=True)
class Config:
    bot_token: str
    admin_ids: list[int]
    database_url: str
    timezone: str
    daily_stats_enabled: bool
    daily_stats_hour: int
    subscription_sync_minutes: int
    reset_stats_password: str


def load_config() -> Config:
    admin_raw = os.getenv("ADMIN_IDS", "")
    admin_ids = [int(x.strip()) for x in admin_raw.split(",") if x.strip()]

    return Config(
        bot_token=os.getenv("BOT_TOKEN", ""),
        admin_ids=admin_ids,
        database_url=os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./referral_bot.db"),
        timezone=os.getenv("TIMEZONE", "Europe/Moscow"),
        daily_stats_enabled=os.getenv("DAILY_STATS_ENABLED", "false").lower() == "true",
        daily_stats_hour=int(os.getenv("DAILY_STATS_HOUR", "9")),
        subscription_sync_minutes=int(os.getenv("SUBSCRIPTION_SYNC_MINUTES", "30")),
        reset_stats_password=os.getenv("RESET_STATS_PASSWORD", ""),
    )


BASE_DIR = Path(__file__).resolve().parent.parent
