from aiogram import F, Router
from aiogram.enums import ChatMemberStatus
from aiogram.types import ChatMemberUpdated
from sqlalchemy import select

from bot.database.db import async_session
from bot.database.models import ReferralStatus, User
from bot.services.subscription_service import NotificationService
from bot.services.user_service import ReferralService, UserService, format_full_name

router = Router(name="chat_member")
notification_service = NotificationService()

JOIN_STATUSES = {
    ChatMemberStatus.MEMBER,
    ChatMemberStatus.ADMINISTRATOR,
    ChatMemberStatus.CREATOR,
    ChatMemberStatus.RESTRICTED,
}

LEAVE_STATUSES = {
    ChatMemberStatus.LEFT,
    ChatMemberStatus.KICKED,  # включает и бан — в API это тот же статус
}


@router.chat_member(F.chat.type.in_({"group", "supergroup"}))
async def on_chat_member_updated(event: ChatMemberUpdated) -> None:
    old_status = event.old_chat_member.status
    new_status = event.new_chat_member.status
    member = event.new_chat_member.user

    if member.is_bot:
        return

    async with async_session() as session:
        user_service = UserService(session)
        referral_service = ReferralService(session)

        db_user, _ = await user_service.get_or_create(member)
        chat_id = event.chat.id

        joined = old_status in LEAVE_STATUSES and new_status in JOIN_STATUSES
        left = old_status in JOIN_STATUSES and new_status in LEAVE_STATUSES

        if joined:
            previous_status = await referral_service.get_membership_status(db_user.id, chat_id)
            is_resubscribe = previous_status == ReferralStatus.LEFT.value

            await referral_service.set_membership_status(
                db_user.id, chat_id, ReferralStatus.IN_GROUP
            )
            await user_service.log_activity(
                db_user.id,
                "group_rejoin" if is_resubscribe else "group_join",
                f"chat_id={chat_id}",
            )

            if db_user.referrer_id:
                result = await session.execute(
                    select(User).where(User.id == db_user.referrer_id)
                )
                referrer = result.scalar_one_or_none()
                if referrer:
                    if is_resubscribe:
                        await notification_service.notify_referrer_resubscribed(
                            event.bot,
                            referrer.telegram_id,
                            format_full_name(member),
                            member.username,
                        )
                    else:
                        await notification_service.notify_referrer_joined(
                            event.bot,
                            referrer.telegram_id,
                            format_full_name(member),
                            member.username,
                        )

        elif left:
            await referral_service.set_membership_status(
                db_user.id, chat_id, ReferralStatus.LEFT
            )
            await user_service.log_activity(
                db_user.id, "group_leave", f"chat_id={chat_id}"
            )

            await notification_service.notify_user_unsubscribed(
                event.bot,
                member.id,
                event.chat.title,
            )

            db_user_full = await user_service.get_with_referrer(member.id)
            if db_user_full and db_user_full.referrer:
                await notification_service.notify_referrer_left(
                    event.bot,
                    db_user_full.referrer.telegram_id,
                    format_full_name(member),
                    member.username,
                )
