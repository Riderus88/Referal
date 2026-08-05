from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import Message

from bot.config import load_config
from bot.database.db import async_session
from bot.services.user_service import GroupService, UserService
from bot.utils.helpers import get_forward_source_chat, get_shared_chat_id

router = Router(name="admin")


def is_admin(message: Message) -> bool:
    config = load_config()
    return message.from_user.id in config.admin_ids


def _resolve_group_from_message(message: Message) -> tuple[int, str | None] | None:
    """Извлечь chat_id и title из пересланного или shared-сообщения."""
    for source in (message, message.reply_to_message):
        if not source:
            continue

        chat = get_forward_source_chat(source)
        if chat:
            return chat.id, chat.title

        shared_chat_id = get_shared_chat_id(source)
        if shared_chat_id:
            return shared_chat_id, None

    return None


@router.message(Command("add_group"), F.func(is_admin))
async def add_group(message: Message) -> None:
    resolved = _resolve_group_from_message(message)
    if not resolved:
        await message.answer(
            "Перешлите сообщение из группы/канала или добавьте бота в группу и "
            "отправьте команду из группы:\n/add_group_here"
        )
        return

    chat_id, title = resolved

    invite_link = None
    try:
        chat_info = await message.bot.get_chat(chat_id)
        title = title or chat_info.title
        if chat_info.invite_link:
            invite_link = chat_info.invite_link
        else:
            link = await message.bot.create_chat_invite_link(chat_id)
            invite_link = link.invite_link
    except Exception:
        pass

    async with async_session() as session:
        group_service = GroupService(session)
        group = await group_service.add_group(chat_id, title or str(chat_id), invite_link)

    await message.answer(
        f"✅ Группа добавлена:\n<b>{group.title}</b>\nID: <code>{group.chat_id}</code>"
    )


@router.message(Command("add_group_here"), F.func(is_admin))
async def add_group_here(message: Message) -> None:
    if message.chat.type not in ("group", "supergroup", "channel"):
        await message.answer("Команда работает только в группе или канале.")
        return

    chat_id = message.chat.id
    title = message.chat.title or str(chat_id)
    invite_link = None

    try:
        chat_info = await message.bot.get_chat(chat_id)
        invite_link = chat_info.invite_link
        if not invite_link and message.chat.type in ("group", "supergroup"):
            link = await message.bot.create_chat_invite_link(chat_id)
            invite_link = link.invite_link
    except Exception:
        pass

    async with async_session() as session:
        group_service = GroupService(session)
        group = await group_service.add_group(chat_id, title, invite_link)

    await message.answer(f"✅ Группа <b>{group.title}</b> добавлена для Force Subscribe.")


@router.message(Command("remove_group"), F.func(is_admin))
async def remove_group(message: Message) -> None:
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Использование: /remove_group <chat_id>")
        return

    try:
        chat_id = int(parts[1])
    except ValueError:
        await message.answer("chat_id должен быть числом.")
        return

    async with async_session() as session:
        group_service = GroupService(session)
        removed = await group_service.remove_group(chat_id)

    if removed:
        await message.answer(f"✅ Группа {chat_id} удалена из проверки подписки.")
    else:
        await message.answer("Группа не найдена.")


@router.message(Command("admin"), F.func(is_admin))
async def admin_help(message: Message) -> None:
    await message.answer(
        "<b>Команды администратора:</b>\n\n"
        "/menu — главное меню\n"
        "/add_group_here — добавить текущую группу\n"
        "/remove_group &lt;chat_id&gt; — удалить группу\n"
        "/users — количество пользователей\n"
        "Админ-панель доступна через ⚙️ Настройки в меню."
    )


@router.message(Command("users"), F.func(is_admin))
async def users_count(message: Message) -> None:
    async with async_session() as session:
        user_service = UserService(session)
        count = await user_service.count_users()
    await message.answer(f"👥 Всего пользователей: {count}")
