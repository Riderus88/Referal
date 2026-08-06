import secrets
from datetime import datetime

from aiogram.types import User as TgUser
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from bot.database.models import ActivityLog, GroupMembership, ReferralStatus, RequiredGroup, User


def generate_referral_code() -> str:
    return secrets.token_urlsafe(6).replace("-", "").replace("_", "")[:8].upper()


def format_username(user: User | None) -> str:
    if not user:
        return "—"
    if user.username:
        return f"@{user.username}"
    name = user.first_name or "Пользователь"
    return name


def format_full_name(user: TgUser | User) -> str:
    parts = [user.first_name or "", user.last_name or ""]
    return " ".join(p for p in parts if p).strip() or "Пользователь"


class UserService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_telegram_id(self, telegram_id: int) -> User | None:
        result = await self.session.execute(
            select(User).where(User.telegram_id == telegram_id)
        )
        return result.scalar_one_or_none()

    async def get_by_referral_code(self, code: str) -> User | None:
        result = await self.session.execute(
            select(User).where(User.referral_code == code.upper())
        )
        return result.scalar_one_or_none()

    async def get_or_create(self, tg_user: TgUser, referrer_code: str | None = None) -> tuple[User, bool]:
        user = await self.get_by_telegram_id(tg_user.id)
        is_new = user is None

        if user is None:
            referrer = None
            if referrer_code:
                referrer = await self.get_by_referral_code(referrer_code)

            user = User(
                telegram_id=tg_user.id,
                username=tg_user.username,
                first_name=tg_user.first_name,
                last_name=tg_user.last_name,
                referral_code=generate_referral_code(),
                referrer_id=referrer.id if referrer and referrer.telegram_id != tg_user.id else None,
            )
            self.session.add(user)
            await self.session.flush()
            await self.log_activity(user.id, "register", f"referrer={referrer.id if referrer else None}")
        else:
            user.username = tg_user.username
            user.first_name = tg_user.first_name
            user.last_name = tg_user.last_name

        await self.session.commit()
        await self.session.refresh(user)
        return user, is_new

    async def get_with_referrer(self, telegram_id: int) -> User | None:
        result = await self.session.execute(
            select(User)
            .options(selectinload(User.referrer))
            .where(User.telegram_id == telegram_id)
        )
        return result.scalar_one_or_none()

    async def get_referrals(self, user_id: int) -> list[User]:
        result = await self.session.execute(
            select(User).where(User.referrer_id == user_id).order_by(User.created_at.desc())
        )
        return list(result.scalars().all())

    async def count_referrals(self, user_id: int) -> int:
        result = await self.session.execute(
            select(func.count()).select_from(User).where(User.referrer_id == user_id)
        )
        return result.scalar_one()

    async def get_all_users(self, limit: int = 50, offset: int = 0) -> list[User]:
        result = await self.session.execute(
            select(User)
            .options(selectinload(User.referrer))
            .order_by(User.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def count_users(self) -> int:
        result = await self.session.execute(select(func.count()).select_from(User))
        return result.scalar_one()

    async def get_all_telegram_ids(self) -> list[int]:
        result = await self.session.execute(select(User.telegram_id))
        return list(result.scalars().all())

    async def has_welcome_been_sent(self, user_id: int) -> bool:
        result = await self.session.execute(
            select(ActivityLog.id)
            .where(
                ActivityLog.user_id == user_id,
                ActivityLog.action == "welcome_sent",
            )
            .limit(1)
        )
        return result.scalar_one_or_none() is not None

    async def log_activity(
        self, user_id: int | None, action: str, details: str | None = None
    ) -> None:
        self.session.add(ActivityLog(user_id=user_id, action=action, details=details))
        await self.session.commit()


class ReferralService:
    PER_PAGE = 5

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_membership_status(self, user_id: int, chat_id: int) -> str:
        result = await self.session.execute(
            select(GroupMembership).where(
                GroupMembership.user_id == user_id,
                GroupMembership.chat_id == chat_id,
            )
        )
        membership = result.scalar_one_or_none()
        return membership.status if membership else ReferralStatus.PENDING.value

    async def is_resubscribe(self, user_id: int, chat_id: int) -> bool:
        """True только если пользователь уже был в группе, вышел и вернулся."""
        result = await self.session.execute(
            select(GroupMembership).where(
                GroupMembership.user_id == user_id,
                GroupMembership.chat_id == chat_id,
            )
        )
        membership = result.scalar_one_or_none()
        if not membership:
            return False
        return (
            membership.status == ReferralStatus.LEFT.value
            and membership.joined_at is not None
        )

    async def set_membership_status(
        self,
        user_id: int,
        chat_id: int,
        status: ReferralStatus,
    ) -> GroupMembership:
        result = await self.session.execute(
            select(GroupMembership).where(
                GroupMembership.user_id == user_id,
                GroupMembership.chat_id == chat_id,
            )
        )
        membership = result.scalar_one_or_none()

        now = datetime.utcnow()
        if membership is None:
            membership = GroupMembership(
                user_id=user_id,
                chat_id=chat_id,
                status=status.value,
                joined_at=now if status == ReferralStatus.IN_GROUP else None,
            )
            self.session.add(membership)
        else:
            membership.status = status.value
            if status == ReferralStatus.IN_GROUP:
                membership.joined_at = membership.joined_at or now
                membership.left_at = None
            elif status == ReferralStatus.LEFT:
                membership.left_at = now

        await self.session.commit()
        await self.session.refresh(membership)
        return membership

    async def count_referrals_by_status(self, referrer_id: int, status: str | None = None) -> int:
        query = (
            select(func.count())
            .select_from(User)
            .where(User.referrer_id == referrer_id)
        )
        if status:
            subq = (
                select(GroupMembership.user_id)
                .where(GroupMembership.status == status)
                .distinct()
            )
            query = query.where(User.id.in_(subq))
        result = await self.session.execute(query)
        return result.scalar_one()

    async def get_referral_stats(self, referrer_id: int) -> dict[str, int]:
        referrals = await self.session.execute(
            select(User).where(User.referrer_id == referrer_id)
        )
        users = list(referrals.scalars().all())
        if not users:
            return {"total": 0, "in_group": 0, "left": 0, "pending": 0}

        user_ids = [u.id for u in users]
        result = await self.session.execute(
            select(GroupMembership.status, func.count())
            .where(GroupMembership.user_id.in_(user_ids))
            .group_by(GroupMembership.status)
        )
        status_counts = dict(result.all())

        in_group = status_counts.get(ReferralStatus.IN_GROUP.value, 0)
        left = status_counts.get(ReferralStatus.LEFT.value, 0)
        pending = len(users) - in_group - left

        return {
            "total": len(users),
            "in_group": in_group,
            "left": left,
            "pending": max(pending, 0),
        }

    async def get_referrals_page(
        self, referrer_id: int, page: int = 1
    ) -> tuple[list[tuple[User, str]], int]:
        result = await self.session.execute(
            select(User)
            .where(User.referrer_id == referrer_id)
            .order_by(User.created_at.desc())
        )
        all_refs = list(result.scalars().all())
        total = len(all_refs)
        total_pages = max(1, (total + self.PER_PAGE - 1) // self.PER_PAGE)
        page = max(1, min(page, total_pages))
        start = (page - 1) * self.PER_PAGE
        page_refs = all_refs[start : start + self.PER_PAGE]

        items: list[tuple[User, str]] = []
        for ref in page_refs:
            status_result = await self.session.execute(
                select(GroupMembership.status)
                .where(GroupMembership.user_id == ref.id)
                .order_by(GroupMembership.updated_at.desc())
                .limit(1)
            )
            status = status_result.scalar_one_or_none() or ReferralStatus.PENDING.value
            items.append((ref, status))

        return items, total_pages

    async def get_top_curators(self, limit: int = 10) -> list[tuple[User, int]]:
        ref_counts = (
            select(User.referrer_id.label("uid"), func.count().label("cnt"))
            .where(User.referrer_id.isnot(None))
            .group_by(User.referrer_id)
            .subquery()
        )
        result = await self.session.execute(
            select(User, ref_counts.c.cnt)
            .join(ref_counts, User.id == ref_counts.c.uid)
            .order_by(ref_counts.c.cnt.desc())
            .limit(limit)
        )
        return [(row[0], row[1]) for row in result.all()]

    async def get_user_rank(self, user_id: int) -> int | None:
        ref_counts = (
            select(User.referrer_id.label("uid"), func.count().label("cnt"))
            .where(User.referrer_id.isnot(None))
            .group_by(User.referrer_id)
            .subquery()
        )
        result = await self.session.execute(
            select(ref_counts.c.uid).order_by(ref_counts.c.cnt.desc())
        )
        for rank, (uid,) in enumerate(result.all(), start=1):
            if uid == user_id:
                return rank
        return None

    async def get_global_stats(self) -> dict[str, int]:
        total_users = (
            await self.session.execute(select(func.count()).select_from(User))
        ).scalar_one()
        active = (
            await self.session.execute(
                select(func.count(func.distinct(GroupMembership.user_id))).where(
                    GroupMembership.status == ReferralStatus.IN_GROUP.value
                )
            )
        ).scalar_one()
        total_referrals = (
            await self.session.execute(
                select(func.count()).select_from(User).where(User.referrer_id.isnot(None))
            )
        ).scalar_one()
        return {
            "total_users": total_users,
            "active": active,
            "total_referrals": total_referrals,
        }


class GroupService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_active_groups(self) -> list[RequiredGroup]:
        result = await self.session.execute(
            select(RequiredGroup).where(RequiredGroup.is_active.is_(True))
        )
        return list(result.scalars().all())

    async def add_group(self, chat_id: int, title: str, invite_link: str | None = None) -> RequiredGroup:
        result = await self.session.execute(
            select(RequiredGroup).where(RequiredGroup.chat_id == chat_id)
        )
        group = result.scalar_one_or_none()
        if group:
            group.title = title
            group.invite_link = invite_link
            group.is_active = True
        else:
            group = RequiredGroup(chat_id=chat_id, title=title, invite_link=invite_link)
            self.session.add(group)
        await self.session.commit()
        await self.session.refresh(group)
        return group

    async def remove_group(self, chat_id: int) -> bool:
        result = await self.session.execute(
            select(RequiredGroup).where(RequiredGroup.chat_id == chat_id)
        )
        group = result.scalar_one_or_none()
        if not group:
            return False
        group.is_active = False
        await self.session.commit()
        return True

    async def get_all_groups(self) -> list[RequiredGroup]:
        result = await self.session.execute(select(RequiredGroup))
        return list(result.scalars().all())

    async def count_groups(self) -> int:
        result = await self.session.execute(
            select(func.count()).select_from(RequiredGroup).where(RequiredGroup.is_active.is_(True))
        )
        return result.scalar_one()


class LogService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_recent_logs(self, limit: int = 20) -> list[ActivityLog]:
        result = await self.session.execute(
            select(ActivityLog)
            .options(selectinload(ActivityLog.user))
            .order_by(ActivityLog.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def reset_stats(self) -> None:
        from sqlalchemy import delete

        await self.session.execute(delete(GroupMembership))
        await self.session.execute(delete(ActivityLog))
        await self.session.commit()
