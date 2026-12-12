from __future__ import annotations

from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Booking, BookingStatus, PortfolioItem, Question, User
from app.utils.timeutil import utcnow


async def collect(session: AsyncSession) -> dict[str, int]:
    rows = await session.execute(
        select(Booking.status, func.count(Booking.id)).group_by(Booking.status)
    )
    by_status = {status: int(count) for status, count in rows.all()}

    users = await session.scalar(select(func.count(User.id))) or 0
    questions = await session.scalar(select(func.count(Question.id))) or 0
    questions_new = await session.scalar(
        select(func.count(Question.id)).where(Question.status == "new")
    ) or 0
    portfolio = await session.scalar(
        select(func.count(PortfolioItem.id)).where(PortfolioItem.is_active.is_(True))
    ) or 0
    week = await session.scalar(
        select(func.count(Booking.id)).where(
            Booking.created_at >= utcnow() - timedelta(days=7)
        )
    ) or 0

    total = sum(by_status.values())
    return {
        "total": total,
        "pending": by_status.get(BookingStatus.PENDING, 0),
        "confirmed": by_status.get(BookingStatus.CONFIRMED, 0),
        "rejected": by_status.get(BookingStatus.REJECTED, 0),
        "cancelled": by_status.get(BookingStatus.CANCELLED, 0),
        "completed": by_status.get(BookingStatus.COMPLETED, 0),
        "users": int(users),
        "questions": int(questions),
        "questions_new": int(questions_new),
        "portfolio": int(portfolio),
        "week": int(week),
    }
