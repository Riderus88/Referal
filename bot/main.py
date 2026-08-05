import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram_dialog import setup_dialogs
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from bot.config import load_config
from bot.database.db import init_db
from bot.dialogs import dialogs
from bot.handlers import admin_router, chat_member_router, start_router
from bot.middlewares.subscription import SubscriptionMiddleware
from bot.services.subscription_service import NotificationService, SubscriptionService
from bot.services.user_service import ReferralService
from bot.database.db import async_session
from bot.utils.helpers import format_number

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def sync_subscriptions(bot: Bot) -> None:
    subscription_service = SubscriptionService()
    checked = await subscription_service.sync_all_memberships(bot)
    logger.info("Автопроверка подписок: проверено %s пользователей", checked)


async def send_daily_stats(bot: Bot) -> None:
    config = load_config()
    async with async_session() as session:
        referral_service = ReferralService(session)
        stats = await referral_service.get_global_stats()

    text = (
        "📊 <b>Ежедневная статистика</b>\n\n"
        f"Пользователей: {format_number(stats['total_users'])}\n"
        f"Активных: {format_number(stats['active'])}\n"
        f"Приглашений: {format_number(stats['total_referrals'])}"
    )
    await NotificationService().send_daily_stats(bot, config.admin_ids, text)


async def main() -> None:
    config = load_config()
    if not config.bot_token:
        raise ValueError("BOT_TOKEN не задан в .env")

    await init_db()

    bot = Bot(
        token=config.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())

    dp.message.middleware(SubscriptionMiddleware())
    dp.callback_query.middleware(SubscriptionMiddleware())

    dp.include_router(start_router)
    dp.include_router(admin_router)
    dp.include_router(chat_member_router)

    for dialog in dialogs:
        dp.include_router(dialog)
    setup_dialogs(dp)

    scheduler = AsyncIOScheduler(timezone=config.timezone)
    scheduler_started = False

    if config.subscription_sync_minutes > 0:
        scheduler.add_job(
            sync_subscriptions,
            IntervalTrigger(minutes=config.subscription_sync_minutes),
            args=[bot],
            id="subscription_sync",
        )
        scheduler_started = True

    if config.daily_stats_enabled:
        scheduler.add_job(
            send_daily_stats,
            CronTrigger(hour=config.daily_stats_hour, minute=0),
            args=[bot],
            id="daily_stats",
        )
        scheduler_started = True

    if scheduler_started:
        scheduler.start()

    logger.info("Бот запущен")
    if config.subscription_sync_minutes > 0:
        await sync_subscriptions(bot)
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await bot.session.close()
        if scheduler_started:
            scheduler.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
