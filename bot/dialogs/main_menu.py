from aiogram.types import CallbackQuery
from aiogram_dialog import DialogManager, Window
from aiogram_dialog.widgets.kbd import Button, Cancel, Row
from aiogram_dialog.widgets.text import Const

from bot.dialogs.getters import get_main_data
from bot.dialogs.states import MenuSG


async def on_profile(callback: CallbackQuery, button: Button, manager: DialogManager) -> None:
    await manager.switch_to(MenuSG.profile)


async def on_referral_link(callback: CallbackQuery, button: Button, manager: DialogManager) -> None:
    await manager.switch_to(MenuSG.referral_link)


async def on_referrals(callback: CallbackQuery, button: Button, manager: DialogManager) -> None:
    manager.dialog_data["ref_page"] = 1
    await manager.switch_to(MenuSG.referrals)


async def on_stats(callback: CallbackQuery, button: Button, manager: DialogManager) -> None:
    await manager.switch_to(MenuSG.stats)


async def on_our_groups(callback: CallbackQuery, button: Button, manager: DialogManager) -> None:
    await manager.switch_to(MenuSG.our_groups)


async def on_settings(callback: CallbackQuery, button: Button, manager: DialogManager) -> None:
    await manager.switch_to(MenuSG.settings)


main_window = Window(
    Const("🏠 <b>Главное меню</b>\n\nВыберите раздел:"),
    Row(
        Button(Const("👤 Мой профиль"), id="profile", on_click=on_profile),
        Button(Const("🔗 Моя ссылка"), id="ref_link", on_click=on_referral_link),
    ),
    Row(
        Button(Const("📊 Статистика"), id="stats", on_click=on_stats),
        Button(Const("👥 Рефералы"), id="referrals", on_click=on_referrals),
    ),
    Row(
        Button(Const("📢 Наши группы"), id="our_groups", on_click=on_our_groups),
        Button(Const("ℹ️ Помощь"), id="help", on_click=lambda c, b, m: c.answer(
            "Используйте реферальную ссылку для приглашения друзей. "
            "За каждого участника группы вы получаете статистику в профиле.",
            show_alert=True,
        )),
        Button(
            Const("⚙️ Настройки"),
            id="settings",
            on_click=on_settings,
            when="is_admin",
        ),
    ),
    Row(
        Cancel(Const("❌ Закрыть"), id="close"),
    ),
    state=MenuSG.main,
    getter=get_main_data,
)
