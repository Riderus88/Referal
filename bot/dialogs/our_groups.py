from aiogram_dialog import Window
from aiogram_dialog.widgets.kbd import Row, SwitchTo
from aiogram_dialog.widgets.text import Const, Format

from bot.dialogs.getters import get_our_groups_data
from bot.dialogs.states import MenuSG

our_groups_window = Window(
    Format(
        "📢 <b>Наши группы</b>\n\n"
        "{groups_text}\n\n"
        "<i>Нажмите на название группы, чтобы перейти.</i>"
    ),
    Row(
        SwitchTo(Const("🔙 Назад"), id="back_main_groups", state=MenuSG.main),
    ),
    state=MenuSG.our_groups,
    getter=get_our_groups_data,
)
