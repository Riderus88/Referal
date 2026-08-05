from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware, Bot
from aiogram.types import CallbackQuery, Message, TelegramObject

from bot.config import load_config
from bot.services.subscription_service import NotificationService, SubscriptionService

subscription_service = SubscriptionService()
notification_service = NotificationService()


class SubscriptionMiddleware(BaseMiddleware):
    """Блокирует доступ к боту без подписки на обязательные каналы/группы."""

    ALLOWED_CALLBACKS = {"check_subscription"}

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        bot: Bot = data["bot"]
        config = load_config()

        user_id = None
        if isinstance(event, Message):
            if event.text:
                allowed_commands = ("/start", "/menu", "/profile", "/add_group", "/add_group_here",
                                    "/remove_group", "/admin", "/users")
                if any(event.text.startswith(cmd) for cmd in allowed_commands):
                    return await handler(event, data)
            user_id = event.from_user.id
        elif isinstance(event, CallbackQuery):
            if event.data in self.ALLOWED_CALLBACKS:
                return await handler(event, data)
            user_id = event.from_user.id

        if user_id is None:
            return await handler(event, data)

        is_subscribed, missing = await subscription_service.check_subscription(bot, user_id)

        if is_subscribed:
            return await handler(event, data)

        text = subscription_service.build_subscribe_text(missing)
        keyboard = subscription_service.build_subscribe_keyboard(missing)

        if isinstance(event, Message):
            await event.answer(text, reply_markup=keyboard)
        elif isinstance(event, CallbackQuery):
            await event.answer("Необходима подписка!", show_alert=True)
            if event.message:
                await event.message.answer(text, reply_markup=keyboard)

        await notification_service.notify_admins_violation(
            bot, config.admin_ids, user_id,
            event.from_user.username if hasattr(event, "from_user") else None,
        )
        return None
