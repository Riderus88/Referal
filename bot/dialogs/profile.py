from aiogram.types import CallbackQuery
from aiogram_dialog import Dialog, DialogManager, Window
from aiogram_dialog.widgets.kbd import Back, Button, Row, SwitchTo
from aiogram_dialog.widgets.text import Const, Format

from bot.dialogs.common import on_refresh, on_share_link
from bot.dialogs.getters import get_profile_data, get_referral_link_data
from bot.dialogs.states import MenuSG


async def go_referrals(callback: CallbackQuery, button: Button, manager: DialogManager) -> None:
    manager.dialog_data["ref_page"] = 1
    await manager.switch_to(MenuSG.referrals)


profile_dialog = Dialog(
    Window(
        Format(
            "👤 <b>Личный кабинет</b>\n\n"
            "📌 Имя: {full_name}\n"
            "🆔 Username: {username}\n"
            "🔗 Пригласил: {invited_by}\n\n"
            "📈 <b>Ваша статистика:</b>\n"
            "├─ 👥 Приглашено: {total_refs} человек\n"
            "├─ ✅ В группе: {in_group}\n"
            "├─ ❌ Покинули: {left}\n"
            "└─ 🏆 Место в топе: {rank}"
        ),
        Row(
            Button(Const("🔄 Обновить"), id="refresh_profile", on_click=on_refresh),
            Button(Const("📤 Поделиться ссылкой"), id="share_profile", on_click=on_share_link),
        ),
        Row(
            SwitchTo(Const("🔙 Назад"), id="back_main", state=MenuSG.main),
        ),
        state=MenuSG.profile,
        getter=get_profile_data,
    ),
    Window(
        Format(
            "🔗 <b>Ваша реферальная ссылка:</b>\n\n"
            "<code>{referral_link}</code>\n\n"
            "👥 По вашей ссылке перешли: {total_refs} человек\n"
            "✅ Вступили в группу: {in_group}"
        ),
        Row(
            Button(
                Const("📋 Копировать ссылку"),
                id="copy_link",
                on_click=lambda c, b, m: c.answer(
                    f"Ссылка скопирована:\n{m.dialog_data.get('referral_link', '')}",
                    show_alert=True,
                ),
            ),
            Button(Const("📤 Поделиться"), id="share_link", on_click=on_share_link),
        ),
        Row(
            Button(Const("📊 Подробнее"), id="to_referrals", on_click=go_referrals),
        ),
        Row(
            SwitchTo(Const("🔙 Назад"), id="back_main2", state=MenuSG.main),
        ),
        state=MenuSG.referral_link,
        getter=get_referral_link_data,
    ),
)
