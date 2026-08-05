from aiogram.types import CallbackQuery
from aiogram_dialog import Dialog, DialogManager, Window
from aiogram_dialog.widgets.kbd import Button, Row, SwitchTo
from aiogram_dialog.widgets.text import Const, Format

from bot.dialogs.common import on_refresh
from bot.dialogs.getters import get_stats_data, get_top_full_data
from bot.dialogs.states import MenuSG


async def on_full_top(callback: CallbackQuery, button: Button, manager: DialogManager) -> None:
    await manager.switch_to(MenuSG.top_full)


stats_dialog = Dialog(
    Window(
        Format(
            "📊 <b>Общая статистика</b>\n\n"
            "Всего пользователей: {total_users}\n"
            "Активных: {active}\n"
            "Приглашений: {total_referrals}\n\n"
            "🏆 <b>Топ-10 кураторов:</b>\n\n"
            "{top_text}"
        ),
        Row(
            Button(Const("🔄 Обновить"), id="refresh_stats", on_click=on_refresh),
            Button(Const("🏆 Весь топ"), id="full_top", on_click=on_full_top),
        ),
        Row(
            SwitchTo(Const("🔙 Назад"), id="back_main_stats", state=MenuSG.main),
        ),
        state=MenuSG.stats,
        getter=get_stats_data,
    ),
    Window(
        Format("🏆 <b>Полный рейтинг кураторов</b>\n\n{top_text}"),
        Row(
            SwitchTo(Const("🔙 Назад"), id="back_stats", state=MenuSG.stats),
        ),
        state=MenuSG.top_full,
        getter=get_top_full_data,
    ),
)
