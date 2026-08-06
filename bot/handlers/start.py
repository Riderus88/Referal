from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, Message, User as TgUser
from aiogram_dialog import DialogManager, StartMode

from bot.database.db import async_session
from bot.dialogs.states import MenuSG
from bot.services.subscription_service import NotificationService, SubscriptionService
from bot.services.user_service import UserService, format_full_name

router = Router(name="start")
subscription_service = SubscriptionService()
notification_service = NotificationService()


async def open_main_menu(dialog_manager: DialogManager) -> None:
    await dialog_manager.start(MenuSG.main, mode=StartMode.RESET_STACK)


async def after_subscription_verified(
    bot,
    user: TgUser,
    dialog_manager: DialogManager,
    *,
    open_profile: bool = False,
) -> None:
    await notification_service.send_welcome_if_needed(bot, user)
    if open_profile:
        await dialog_manager.start(MenuSG.profile, mode=StartMode.RESET_STACK)
    else:
        await open_main_menu(dialog_manager)


@router.message(CommandStart(deep_link=True))
async def cmd_start_deep_link(message: Message, command: CommandStart, dialog_manager: DialogManager) -> None:
    referrer_code = None
    if command.args and command.args.startswith("ref_"):
        referrer_code = command.args[4:]

    async with async_session() as session:
        user_service = UserService(session)
        user, is_new = await user_service.get_or_create(message.from_user, referrer_code)

        if is_new and user.referrer_id:
            from sqlalchemy import select
            from bot.database.models import User

            result = await session.execute(select(User).where(User.id == user.referrer_id))
            referrer = result.scalar_one_or_none()
            if referrer:
                await notification_service.notify_referrer_link_click(
                    message.bot,
                    referrer.telegram_id,
                    format_full_name(message.from_user),
                    message.from_user.username,
                )

    is_subscribed, missing = await subscription_service.check_subscription(
        message.bot, message.from_user.id
    )
    if not is_subscribed:
        await message.answer(
            subscription_service.build_subscribe_text(missing),
            reply_markup=subscription_service.build_subscribe_keyboard(missing),
        )
        return

    await after_subscription_verified(message.bot, message.from_user, dialog_manager)


@router.message(CommandStart())
@router.message(Command("menu"))
@router.message(Command("profile"))
async def cmd_start(message: Message, dialog_manager: DialogManager) -> None:
    async with async_session() as session:
        user_service = UserService(session)
        await user_service.get_or_create(message.from_user)

    is_subscribed, missing = await subscription_service.check_subscription(
        message.bot, message.from_user.id
    )
    if not is_subscribed:
        await message.answer(
            subscription_service.build_subscribe_text(missing),
            reply_markup=subscription_service.build_subscribe_keyboard(missing),
        )
        return

    open_profile = bool(message.text and message.text.startswith("/profile"))
    await after_subscription_verified(
        message.bot,
        message.from_user,
        dialog_manager,
        open_profile=open_profile,
    )


@router.callback_query(F.data == "check_subscription")
async def check_subscription_callback(callback: CallbackQuery, dialog_manager: DialogManager) -> None:
    is_subscribed, missing = await subscription_service.check_subscription(
        callback.bot, callback.from_user.id
    )

    if is_subscribed:
        await callback.answer("✅ Подписка подтверждена!", show_alert=True)
        if callback.message:
            await callback.message.delete()
        await after_subscription_verified(callback.bot, callback.from_user, dialog_manager)
    else:
        await callback.answer("❌ Вы ещё не подписались на все каналы", show_alert=True)
        if callback.message:
            await callback.message.edit_text(
                subscription_service.build_subscribe_text(missing),
                reply_markup=subscription_service.build_subscribe_keyboard(missing),
            )
