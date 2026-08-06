import asyncio
import logging

from aiogram import Bot
from aiogram.enums import ChatMemberStatus
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.types import User as TgUser

from bot.database.db import async_session
from bot.database.models import ReferralStatus
from bot.services.user_service import GroupService, ReferralService, UserService, format_full_name, format_username
from bot.utils.helpers import build_referral_link, build_welcome_message

logger = logging.getLogger(__name__)


class SubscriptionService:
    MEMBER_STATUSES = {
        ChatMemberStatus.MEMBER,
        ChatMemberStatus.ADMINISTRATOR,
        ChatMemberStatus.CREATOR,
        ChatMemberStatus.RESTRICTED,
    }

    async def sync_user_memberships(self, bot: Bot, telegram_id: int) -> None:
        """Обновить статус подписки пользователя в БД по данным Telegram API."""
        async with async_session() as session:
            user_service = UserService(session)
            group_service = GroupService(session)
            referral_service = ReferralService(session)

            db_user = await user_service.get_by_telegram_id(telegram_id)
            if not db_user:
                return

            groups = await group_service.get_active_groups()
            for group in groups:
                try:
                    member = await bot.get_chat_member(group.chat_id, telegram_id)
                    new_status = (
                        ReferralStatus.IN_GROUP
                        if member.status in self.MEMBER_STATUSES
                        else ReferralStatus.LEFT
                    )
                    old_status = await referral_service.get_membership_status(
                        db_user.id, group.chat_id
                    )
                    if (
                        old_status == ReferralStatus.IN_GROUP.value
                        and new_status == ReferralStatus.LEFT
                    ):
                        notifier = NotificationService()
                        await notifier.notify_user_unsubscribed(
                            bot, telegram_id, group.title
                        )

                    await referral_service.set_membership_status(
                        db_user.id, group.chat_id, new_status
                    )
                except Exception:
                    logger.debug(
                        "Не удалось проверить подписку user=%s chat=%s",
                        telegram_id,
                        group.chat_id,
                    )

    async def sync_all_memberships(self, bot: Bot) -> int:
        """Проверить подписки всех пользователей. Возвращает число проверенных."""
        async with async_session() as session:
            user_service = UserService(session)
            telegram_ids = await user_service.get_all_telegram_ids()

        checked = 0
        for telegram_id in telegram_ids:
            await self.sync_user_memberships(bot, telegram_id)
            checked += 1
            await asyncio.sleep(0.05)
        return checked

    async def check_subscription(self, bot: Bot, user_id: int) -> tuple[bool, list]:
        await self.sync_user_memberships(bot, user_id)

        async with async_session() as session:
            group_service = GroupService(session)
            groups = await group_service.get_active_groups()

        if not groups:
            return True, []

        not_subscribed = []
        for group in groups:
            try:
                member = await bot.get_chat_member(group.chat_id, user_id)
                if member.status not in self.MEMBER_STATUSES:
                    not_subscribed.append(group)
            except Exception:
                not_subscribed.append(group)

        return len(not_subscribed) == 0, not_subscribed

    def build_subscribe_keyboard(self, groups: list) -> InlineKeyboardMarkup:
        buttons = []
        for group in groups:
            if group.invite_link:
                buttons.append([
                    InlineKeyboardButton(
                        text=f"📢 Подписаться: {group.title}",
                        url=group.invite_link,
                    )
                ])
        buttons.append([
            InlineKeyboardButton(text="✅ Проверить подписку", callback_data="check_subscription")
        ])
        return InlineKeyboardMarkup(inline_keyboard=buttons)

    def build_subscribe_text(self, groups: list) -> str:
        lines = ["⚠️ <b>Для использования бота необходимо подписаться:</b>\n"]
        for group in groups:
            lines.append(f"• {group.title}")
        lines.append(
            "\nПосле подписки отправьте /start — бот проверит автоматически."
        )
        return "\n".join(lines)


class NotificationService:
    async def send_welcome_if_needed(self, bot: Bot, tg_user: TgUser) -> None:
        async with async_session() as session:
            user_service = UserService(session)
            db_user = await user_service.get_with_referrer(tg_user.id)
            if not db_user:
                db_user, _ = await user_service.get_or_create(tg_user)
                db_user = await user_service.get_with_referrer(tg_user.id)
            if not db_user or await user_service.has_welcome_been_sent(db_user.id):
                return

            me = await bot.get_me()
            referral_link = build_referral_link(me.username, db_user.referral_code)
            curator = format_username(db_user.referrer) if db_user.referrer else "нет"
            text = build_welcome_message(format_full_name(tg_user), curator, referral_link)

            try:
                await bot.send_message(tg_user.id, text)
                await user_service.log_activity(db_user.id, "welcome_sent")
            except Exception:
                logger.exception("Не удалось отправить приветствие user=%s", tg_user.id)

    async def notify_referrer_link_click(
        self, bot: Bot, referrer_telegram_id: int, new_user_name: str, username: str | None
    ) -> None:
        uname = f"@{username}" if username else new_user_name
        text = f"🔗 Пользователь <b>{new_user_name}</b> ({uname}) перешёл по вашей ссылке!"
        try:
            await bot.send_message(referrer_telegram_id, text)
        except Exception:
            pass

    async def notify_referrer_joined(
        self, bot: Bot, referrer_telegram_id: int, member_name: str, username: str | None
    ) -> None:
        uname = f"@{username}" if username else "без username"
        text = f"✅ Новый участник: <b>{member_name}</b> ({uname})"
        try:
            await bot.send_message(referrer_telegram_id, text)
        except Exception:
            pass

    async def notify_referrer_resubscribed(
        self, bot: Bot, referrer_telegram_id: int, member_name: str, username: str | None
    ) -> None:
        uname = f"@{username}" if username else "без username"
        text = f"🔄 Участник <b>{member_name}</b> ({uname}) снова подписался на группу"
        try:
            await bot.send_message(referrer_telegram_id, text)
        except Exception:
            pass

    async def notify_user_unsubscribed(
        self, bot: Bot, telegram_id: int, group_title: str | None = None
    ) -> None:
        subscription_service = SubscriptionService()
        async with async_session() as session:
            group_service = GroupService(session)
            groups = await group_service.get_active_groups()

        if not groups:
            return

        lines = [
            "⚠️ <b>Вы отписались от обязательной группы</b>\n",
        ]
        if group_title:
            lines.append(f"Группа: <b>{group_title}</b>\n")
        lines.append("Для продолжения работы с ботом подпишитесь снова:")
        for group in groups:
            lines.append(f"• {group.title}")
        lines.append("\nПосле подписки отправьте /start — бот проверит автоматически.")

        try:
            await bot.send_message(
                telegram_id,
                "\n".join(lines),
                reply_markup=subscription_service.build_subscribe_keyboard(groups),
            )
        except Exception:
            pass

    async def notify_referrer_left(
        self, bot: Bot, referrer_telegram_id: int, member_name: str, username: str | None
    ) -> None:
        uname = f"@{username}" if username else "без username"
        text = f"❌ Участник <b>{member_name}</b> ({uname}) покинул группу"
        try:
            await bot.send_message(referrer_telegram_id, text)
        except Exception:
            pass

    async def notify_admins_violation(
        self, bot: Bot, admin_ids: list[int], user_id: int, username: str | None
    ) -> None:
        uname = f"@{username}" if username else str(user_id)
        text = f"⚠️ Пользователь {uname} (ID: {user_id}) не прошёл проверку подписки"
        for admin_id in admin_ids:
            try:
                await bot.send_message(admin_id, text)
            except Exception:
                pass

    async def send_daily_stats(self, bot: Bot, admin_ids: list[int], stats_text: str) -> None:
        for admin_id in admin_ids:
            try:
                await bot.send_message(admin_id, stats_text)
            except Exception:
                pass

    async def broadcast(self, bot: Bot, user_ids: list[int], text: str) -> tuple[int, int]:
        success = 0
        failed = 0
        for uid in user_ids:
            try:
                await bot.send_message(uid, text)
                success += 1
            except Exception:
                failed += 1
        return success, failed
