from aiogram.types import User as TgUser
from aiogram_dialog import DialogManager

from bot.config import load_config
from bot.database.db import async_session
from bot.services.user_service import ReferralService, UserService, format_username
from bot.utils.helpers import build_referral_link, format_number, status_label


async def get_main_data(dialog_manager: DialogManager, **kwargs) -> dict:
    config = load_config()
    event = dialog_manager.event
    user: TgUser = event.from_user
    is_admin = user.id in config.admin_ids
    return {"is_admin": is_admin}


async def get_profile_data(dialog_manager: DialogManager, **kwargs) -> dict:
    user: TgUser = dialog_manager.event.from_user
    bot = dialog_manager.middleware_data["bot"]
    me = await bot.get_me()

    async with async_session() as session:
        user_service = UserService(session)
        referral_service = ReferralService(session)

        db_user = await user_service.get_with_referrer(user.id)
        if not db_user:
            db_user, _ = await user_service.get_or_create(user)

        stats = await referral_service.get_referral_stats(db_user.id)
        rank = await referral_service.get_user_rank(db_user.id)

        if db_user.referrer:
            invited_by = format_username(db_user.referrer)
        else:
            invited_by = "Нет куратора"

        referral_link = build_referral_link(me.username, db_user.referral_code)
        dialog_manager.dialog_data["referral_link"] = referral_link

        full_name = " ".join(
            p for p in [db_user.first_name, db_user.last_name] if p
        ) or "Пользователь"

        return {
            "full_name": full_name,
            "username": f"@{db_user.username}" if db_user.username else "—",
            "invited_by": invited_by,
            "total_refs": stats["total"],
            "in_group": stats["in_group"],
            "left": stats["left"],
            "rank": f"#{rank}" if rank else "—",
            "referral_link": referral_link,
        }


async def get_referral_link_data(dialog_manager: DialogManager, **kwargs) -> dict:
    data = await get_profile_data(dialog_manager, **kwargs)
    return {
        "referral_link": data["referral_link"],
        "total_refs": data["total_refs"],
        "in_group": data["in_group"],
    }


async def get_referrals_data(dialog_manager: DialogManager, **kwargs) -> dict:
    user: TgUser = dialog_manager.event.from_user
    page = dialog_manager.dialog_data.get("ref_page", 1)

    async with async_session() as session:
        user_service = UserService(session)
        referral_service = ReferralService(session)

        db_user = await user_service.get_by_telegram_id(user.id)
        if not db_user:
            return {"referrals_text": "У вас пока нет рефералов.", "page": 1, "total_pages": 1, "pages": [1]}

        items, total_pages = await referral_service.get_referrals_page(db_user.id, page)
        dialog_manager.dialog_data["ref_page"] = page
        dialog_manager.dialog_data["ref_total_pages"] = total_pages

        if not items:
            referrals_text = "У вас пока нет рефералов."
        else:
            lines = []
            for ref, status in items:
                uname = f"@{ref.username}" if ref.username else ref.first_name or "—"
                lines.append(f"{uname} — {status_label(status)}")
            referrals_text = "\n\n".join(lines)

        pages = list(range(1, total_pages + 1))
        return {
            "referrals_text": referrals_text,
            "page": page,
            "total_pages": total_pages,
            "pages": pages,
        }


async def get_stats_data(dialog_manager: DialogManager, **kwargs) -> dict:
    async with async_session() as session:
        referral_service = ReferralService(session)
        global_stats = await referral_service.get_global_stats()
        top = await referral_service.get_top_curators(10)

        if top:
            top_lines = []
            for curator, count in top:
                uname = format_username(curator)
                word = "приглашение" if count % 10 == 1 and count % 100 != 11 else (
                    "приглашения" if count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14) else "приглашений"
                )
                top_lines.append(f"{uname} — {count} {word}")
            top_text = "\n".join(top_lines)
        else:
            top_text = "Пока нет данных"

        return {
            "total_users": format_number(global_stats["total_users"]),
            "active": format_number(global_stats["active"]),
            "total_referrals": format_number(global_stats["total_referrals"]),
            "top_text": top_text,
        }


async def get_settings_data(dialog_manager: DialogManager, **kwargs) -> dict:
    async with async_session() as session:
        from bot.services.user_service import GroupService, ReferralService

        referral_service = ReferralService(session)
        group_service = GroupService(session)

        stats = await referral_service.get_global_stats()
        groups_count = await group_service.count_groups()

        return {
            "total_users": format_number(stats["total_users"]),
            "groups_count": groups_count,
            "total_referrals": format_number(stats["total_referrals"]),
        }


async def get_groups_data(dialog_manager: DialogManager, **kwargs) -> dict:
    async with async_session() as session:
        from bot.services.user_service import GroupService

        group_service = GroupService(session)
        groups = await group_service.get_all_groups()

        if not groups:
            groups_text = "Группы не добавлены.\n\nДобавьте бота в группу как администратора и используйте команду:\n/add_group"
        else:
            lines = []
            for g in groups:
                status = "✅" if g.is_active else "❌"
                lines.append(f"{status} {g.title} (<code>{g.chat_id}</code>)")
            groups_text = "\n".join(lines)

        return {"groups_text": groups_text}


async def get_our_groups_data(dialog_manager: DialogManager, **kwargs) -> dict:
    async with async_session() as session:
        from bot.services.user_service import GroupService

        group_service = GroupService(session)
        groups = await group_service.get_active_groups()

    if not groups:
        groups_text = "Пока нет доступных групп."
    else:
        lines = []
        for group in groups:
            if group.invite_link:
                lines.append(f'• <a href="{group.invite_link}">{group.title}</a>')
            else:
                lines.append(f"• {group.title} — <i>ссылка временно недоступна</i>")
        groups_text = "\n".join(lines)

    return {"groups_text": groups_text}


async def get_logs_data(dialog_manager: DialogManager, **kwargs) -> dict:
    async with async_session() as session:
        from bot.services.user_service import LogService

        log_service = LogService(session)
        logs = await log_service.get_recent_logs(15)

        if not logs:
            logs_text = "Логов пока нет."
        else:
            lines = []
            for log in logs:
                ts = log.created_at.strftime("%d.%m %H:%M")
                user_part = format_username(log.user) if log.user else "—"
                lines.append(f"[{ts}] {log.action}: {user_part}")
                if log.details:
                    lines.append(f"  ↳ {log.details}")
            logs_text = "\n".join(lines)

        return {"logs_text": logs_text}


async def get_users_list_data(dialog_manager: DialogManager, **kwargs) -> dict:
    page = dialog_manager.dialog_data.get("users_page", 1)
    per_page = 10

    async with async_session() as session:
        user_service = UserService(session)
        total = await user_service.count_users()
        total_pages = max(1, (total + per_page - 1) // per_page)
        page = max(1, min(page, total_pages))
        users = await user_service.get_all_users(limit=per_page, offset=(page - 1) * per_page)

        if not users:
            users_text = "Пользователей нет."
        else:
            lines = []
            for u in users:
                uname = format_username(u)
                referrer = format_username(u.referrer) if u.referrer else "—"
                lines.append(f"{uname} | куратор: {referrer}")
            users_text = "\n".join(lines)

        return {
            "users_text": users_text,
            "page": page,
            "total_pages": total_pages,
        }


async def get_top_full_data(dialog_manager: DialogManager, **kwargs) -> dict:
    async with async_session() as session:
        referral_service = ReferralService(session)
        top = await referral_service.get_top_curators(50)

        if not top:
            top_text = "Пока нет данных"
        else:
            lines = []
            for i, (curator, count) in enumerate(top, 1):
                uname = format_username(curator)
                lines.append(f"{i}. {uname} — {count}")
            top_text = "\n".join(lines)

        return {"top_text": top_text}
