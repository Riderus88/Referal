from aiogram.types import CallbackQuery, Message
from aiogram_dialog import DialogManager
from aiogram_dialog.widgets.kbd import Button
from aiogram_dialog.widgets.text import Const


async def on_close(callback: CallbackQuery, button: Button, manager: DialogManager) -> None:
    await manager.done()
    await callback.message.delete()


async def on_refresh(callback: CallbackQuery, button: Button, manager: DialogManager) -> None:
    await callback.answer("Обновлено")
    await manager.show()


async def on_share_link(callback: CallbackQuery, button: Button, manager: DialogManager) -> None:
    link = manager.dialog_data.get("referral_link", "")
    from bot.utils.helpers import share_url

    share = share_url(link)
    await callback.answer()
    await callback.message.answer(f"📤 <a href='{share}'>Нажмите, чтобы поделиться ссылкой</a>")


async def on_copy_link(callback: CallbackQuery, button: Button, manager: DialogManager) -> None:
    link = manager.dialog_data.get("referral_link", "")
    await callback.answer(f"Ссылка: {link}", show_alert=True)
