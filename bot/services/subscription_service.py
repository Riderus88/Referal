from aiogram import Bot
from aiogram.enums import ChatMemberStatus
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot.database.db import async_session
from bot.services.user_service import GroupService, format_full_name, format_username


class SubscriptionService:
    MEMBER_STATUSES = {
        ChatMemberStatus.MEMBER,
        ChatMemberStatus.ADMINISTRATOR,
        ChatMemberStatus.CREATOR,
        ChatMemberStatus.RESTRICTED,
    }

    async def check_subscription(self, bot: Bot, user_id: int) -> tuple[bool, list]:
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
        lines.append("\nПосле подписки нажмите «Проверить подписку».")
        return "\n".join(lines)


class NotificationService:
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
