from aiogram.types import CallbackQuery
from aiogram_dialog import Dialog, DialogManager, Window
from aiogram_dialog.widgets.kbd import Button, Row, Select, SwitchTo
from aiogram_dialog.widgets.text import Const, Format

from bot.dialogs.getters import get_referrals_data
from bot.dialogs.states import MenuSG


async def on_page_prev(callback: CallbackQuery, button: Button, manager: DialogManager) -> None:
    page = manager.dialog_data.get("ref_page", 1)
    if page > 1:
        manager.dialog_data["ref_page"] = page - 1
    await manager.show()


async def on_page_next(callback: CallbackQuery, button: Button, manager: DialogManager) -> None:
    page = manager.dialog_data.get("ref_page", 1)
    total = manager.dialog_data.get("ref_total_pages", 1)
    if page < total:
        manager.dialog_data["ref_page"] = page + 1
    await manager.show()


async def on_page_selected(
    callback: CallbackQuery, widget: Select, manager: DialogManager, item_id: str
) -> None:
    manager.dialog_data["ref_page"] = int(item_id)
    await manager.show()


referrals_dialog = Dialog(
    Window(
        Format(
            "👥 <b>Ваши рефералы</b> (страница {page}/{total_pages}):\n\n"
            "{referrals_text}"
        ),
        Row(
            Button(Const("◀️ Назад"), id="prev_page", on_click=on_page_prev),
            Select(
                Format("{item}"),
                id="page_select",
                item_id_getter=lambda x: str(x),
                items="pages",
                on_click=on_page_selected,
            ),
            Button(Const("Вперед ▶️"), id="next_page", on_click=on_page_next),
        ),
        Row(
            SwitchTo(Const("🔙 В меню"), id="back_main_refs", state=MenuSG.main),
        ),
        state=MenuSG.referrals,
        getter=get_referrals_data,
    ),
)
