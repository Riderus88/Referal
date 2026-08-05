from aiogram.types import CallbackQuery, Message
from aiogram_dialog import DialogManager, Window
from aiogram_dialog.widgets.input import MessageInput
from aiogram_dialog.widgets.kbd import Button, Row, SwitchTo
from aiogram_dialog.widgets.text import Const, Format

from bot.config import load_config
from bot.database.db import async_session
from bot.dialogs.getters import get_groups_data, get_logs_data, get_settings_data, get_users_list_data
from bot.dialogs.states import MenuSG
from bot.services.subscription_service import NotificationService
from bot.services.user_service import LogService, UserService


async def on_broadcast_start(callback: CallbackQuery, button: Button, manager: DialogManager) -> None:
    await manager.switch_to(MenuSG.broadcast)
    await callback.message.answer("📨 Отправьте текст рассылки следующим сообщением:")


async def on_broadcast_message(message: Message, widget: MessageInput, manager: DialogManager) -> None:
    bot = manager.middleware_data["bot"]

    async with async_session() as session:
        user_service = UserService(session)
        users = await user_service.get_all_users(limit=10000)
        user_ids = [u.telegram_id for u in users]

    notifier = NotificationService()
    success, failed = await notifier.broadcast(bot, user_ids, message.text or "")
    await message.answer(f"✅ Рассылка завершена.\nОтправлено: {success}\nОшибок: {failed}")
    await manager.switch_to(MenuSG.settings)


async def on_reset_stats_start(callback: CallbackQuery, button: Button, manager: DialogManager) -> None:
    config = load_config()
    if not config.reset_stats_password:
        await callback.answer(
            "Пароль не задан. Укажите RESET_STATS_PASSWORD в .env",
            show_alert=True,
        )
        return
    await manager.switch_to(MenuSG.reset_stats_confirm)


async def on_reset_stats_password(message: Message, widget: MessageInput, manager: DialogManager) -> None:
    config = load_config()

    try:
        await message.delete()
    except Exception:
        pass

    if (message.text or "") != config.reset_stats_password:
        await message.answer("❌ Неверный пароль. Сброс отменён.")
        await manager.switch_to(MenuSG.settings)
        return

    async with async_session() as session:
        log_service = LogService(session)
        await log_service.reset_stats()

    await message.answer("✅ Статистика сброшена.")
    await manager.switch_to(MenuSG.settings)


async def on_users_prev(callback: CallbackQuery, button: Button, manager: DialogManager) -> None:
    page = manager.dialog_data.get("users_page", 1)
    if page > 1:
        manager.dialog_data["users_page"] = page - 1
    await manager.show()


async def on_users_next(callback: CallbackQuery, button: Button, manager: DialogManager) -> None:
    page = manager.dialog_data.get("users_page", 1)
    manager.dialog_data["users_page"] = page + 1
    await manager.show()


settings_window = Window(
    Format(
        "⚙️ <b>Админ-панель</b>\n\n"
        "👥 Пользователей: {total_users}\n"
        "📋 Групп: {groups_count}\n"
        "🔗 Рефералов: {total_referrals}\n\n"
        "Выберите раздел:"
    ),
    Row(
        SwitchTo(Const("📋 Общая статистика"), id="to_stats", state=MenuSG.stats),
    ),
    Row(
        SwitchTo(Const("👥 Управление группами"), id="to_groups", state=MenuSG.group_management),
    ),
    Row(
        Button(Const("📨 Рассылка"), id="broadcast", on_click=on_broadcast_start),
    ),
    Row(
        SwitchTo(Const("📜 Логи активности"), id="to_logs", state=MenuSG.logs),
    ),
    Row(
        SwitchTo(Const("👤 Список пользователей"), id="to_users", state=MenuSG.users_list),
    ),
    Row(
        Button(Const("🗑 Сброс статистики"), id="reset_stats", on_click=on_reset_stats_start),
    ),
    Row(
        SwitchTo(Const("🔙 Назад"), id="back_main_admin", state=MenuSG.main),
    ),
    state=MenuSG.settings,
    getter=get_settings_data,
)

reset_stats_confirm_window = Window(
    Const(
        "🗑 <b>Сброс статистики</b>\n\n"
        "⚠️ Будут удалены членства в группах и логи активности.\n"
        "Пользователи и группы останутся.\n\n"
        "Отправьте пароль следующим сообщением:"
    ),
    MessageInput(on_reset_stats_password),
    Row(
        SwitchTo(Const("🔙 Отмена"), id="cancel_reset_stats", state=MenuSG.settings),
    ),
    state=MenuSG.reset_stats_confirm,
)

group_management_window = Window(
    Format(
        "👥 <b>Управление группами</b>\n\n"
        "{groups_text}\n\n"
        "<i>Добавить: перешлите сообщение из группы и /add_group\n"
        "Удалить: /remove_group &lt;chat_id&gt;</i>"
    ),
    Row(
        SwitchTo(Const("🔙 Назад"), id="back_settings", state=MenuSG.settings),
    ),
    state=MenuSG.group_management,
    getter=get_groups_data,
)

logs_window = Window(
    Format("📜 <b>Логи активности</b>\n\n{logs_text}"),
    Row(
        SwitchTo(Const("🔙 Назад"), id="back_settings_logs", state=MenuSG.settings),
    ),
    state=MenuSG.logs,
    getter=get_logs_data,
)

users_list_window = Window(
    Format(
        "👤 <b>Список пользователей</b> (стр. {page}/{total_pages})\n\n"
        "{users_text}"
    ),
    Row(
        Button(Const("◀️"), id="users_prev", on_click=on_users_prev),
        Button(Const("▶️"), id="users_next", on_click=on_users_next),
    ),
    Row(
        SwitchTo(Const("🔙 Назад"), id="back_settings_users", state=MenuSG.settings),
    ),
    state=MenuSG.users_list,
    getter=get_users_list_data,
)

broadcast_window = Window(
    Const("📨 Ожидание текста рассылки..."),
    MessageInput(on_broadcast_message),
    Row(
        SwitchTo(Const("🔙 Отмена"), id="cancel_broadcast", state=MenuSG.settings),
    ),
    state=MenuSG.broadcast,
)
