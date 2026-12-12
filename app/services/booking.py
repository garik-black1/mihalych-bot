from __future__ import annotations

from datetime import date, datetime, timedelta
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import settings
from app.db.models import (
    Booking,
    BookingEvent,
    BookingMedia,
    BookingStatus,
    Service,
    Slot,
    User,
)
from app.utils.timeutil import (
    now_local,
    slot_datetime,
    today_local,
    utcnow,
    work_time_options,
)

STATUSES_ACTIVE = (BookingStatus.PENDING, BookingStatus.CONFIRMED)


class BookingError(Exception):
    """Некорректное действие с заявкой."""


class SlotTakenError(BookingError):
    """Время уже занято — защита от двойной записи."""


# ─────────────────────────── слоты ───────────────────────────


def slot_days() -> list[date]:
    workdays = settings.workday_numbers
    days: list[date] = []
    for offset in range(1, settings.slot_days_ahead + 1):
        day = today_local() + timedelta(days=offset)
        if day.weekday() in workdays:
            days.append(day)
    return days


async def taken_slots(session: AsyncSession) -> set[tuple[date, str]]:
    rows = await session.execute(
        select(Slot.day, Slot.time)
        .join(Booking, Booking.slot_id == Slot.id)
        .where(Booking.status.in_(STATUSES_ACTIVE))
    )
    return {(row[0], row[1]) for row in rows.all()}


async def free_slots(session: AsyncSession) -> dict[date, list[str]]:
    taken = await taken_slots(session)
    options = work_time_options()
    result: dict[date, list[str]] = {}
    for day in slot_days():
        free = [at for at in options if (day, at) not in taken]
        if free:
            result[day] = free
    return result


async def _get_or_create_slot(session: AsyncSession, day: date, at: str) -> Slot:
    slot = await session.scalar(select(Slot).where(Slot.day == day, Slot.time == at))
    if slot:
        return slot
    slot = Slot(day=day, time=at)
    try:
        async with session.begin_nested():
            session.add(slot)
            await session.flush()
    except IntegrityError:
        slot = await session.scalar(select(Slot).where(Slot.day == day, Slot.time == at))
        if slot is None:
            raise SlotTakenError("Не удалось зарезервировать время") from None
    return slot


async def _assert_slot_free(session: AsyncSession, slot: Slot) -> None:
    existing = await session.scalar(select(Booking.id).where(Booking.slot_id == slot.id))
    if existing:
        raise SlotTakenError("Это время уже занято")


# ─────────────────────────── создание ───────────────────────────


async def find_recent_duplicate(
    session: AsyncSession,
    user: User,
    *,
    car: str,
    day: date | None,
    at: str | None,
    service_id: int | None = None,
) -> Booking | None:
    query = (
        select(Booking)
        .where(
            Booking.user_id == user.id,
            Booking.status.in_(STATUSES_ACTIVE),
            Booking.created_at >= utcnow() - timedelta(minutes=10),
            Booking.car == car,
        )
        .options(selectinload(Booking.media), selectinload(Booking.user))
        .order_by(Booking.id.desc())
    )
    if service_id is None:
        query = query.where(Booking.service_id.is_(None))
    else:
        query = query.where(Booking.service_id == service_id)
    if day is None:
        query = query.where(Booking.preferred_date.is_(None))
    else:
        query = query.where(Booking.preferred_date == day)
    query = query.where(Booking.preferred_time == at)
    return await session.scalar(query)


async def create_booking(
    session: AsyncSession,
    user: User,
    *,
    service: Service | None,
    car: str,
    car_year: int | None,
    problem: str,
    day: date | None,
    at: str | None,
    name: str,
    phone: str,
    media: list[dict[str, str]] | None = None,
    slot_mode: bool = False,
    source: str = "new",
) -> tuple[Booking, bool]:
    """Создаёт заявку. Возвращает (заявка, была_ли_создана_новая)."""
    if source == "new":
        duplicate = await find_recent_duplicate(
            session,
            user,
            car=car,
            day=day,
            at=at,
            service_id=service.id if service else None,
        )
        if duplicate:
            return duplicate, False

    booking = Booking(
        code=f"tmp-{uuid4().hex[:10]}",
        user_id=user.id,
        service_id=service.id if service else None,
        service_title=service.title if service else "Консультация",
        car=car,
        car_year=car_year,
        problem=problem,
        preferred_date=day,
        preferred_time=at,
        client_name=name,
        client_phone=phone,
        status=BookingStatus.PENDING,
        source=source,
    )

    if slot_mode and day and at:
        slot = await _get_or_create_slot(session, day, at)
        await _assert_slot_free(session, slot)
        booking.slot_id = slot.id

    try:
        async with session.begin_nested():
            session.add(booking)
            await session.flush()
    except IntegrityError as exc:
        raise SlotTakenError("Это время только что заняли") from exc

    booking.code = f"M-{booking.id:06d}"

    for position, item in enumerate((media or [])[: settings.max_media_files]):
        session.add(
            BookingMedia(
                booking_id=booking.id,
                file_id=item["file_id"],
                kind=item.get("kind", "photo"),
                position=position,
            )
        )

    session.add(
        BookingEvent(
            booking_id=booking.id,
            action="created",
            actor_id=user.tg_id,
            note=f"source={source}",
        )
    )

    if not user.phone:
        user.phone = phone

    await session.flush()
    await session.refresh(booking)
    return booking, True


# ─────────────────────────── статусы ───────────────────────────


def _event(session: AsyncSession, booking: Booking, action: str, actor_id: int | None, note: str = "") -> None:
    session.add(
        BookingEvent(booking_id=booking.id, action=action, actor_id=actor_id, note=note[:500])
    )


async def confirm_booking(session: AsyncSession, booking: Booking, actor_id: int) -> None:
    if booking.status != BookingStatus.PENDING:
        raise BookingError("Заявка уже обработана")
    if await confirmed_overlap(
        session, booking.preferred_date, booking.preferred_time, exclude_id=booking.id
    ):
        raise BookingError(
            "На это время уже есть подтверждённая запись. "
            "Отклоните дубль или предложите клиенту другое время."
        )
    booking.status = BookingStatus.CONFIRMED
    booking.confirmed_at = utcnow()
    booking.reminded = False
    _event(session, booking, "confirmed", actor_id)
    await session.flush()


async def reject_booking(
    session: AsyncSession, booking: Booking, actor_id: int, reason: str = ""
) -> None:
    if booking.status != BookingStatus.PENDING:
        raise BookingError("Заявка уже обработана")
    booking.status = BookingStatus.REJECTED
    booking.reject_reason = reason[:300]
    booking.slot_id = None
    _event(session, booking, "rejected", actor_id, reason)
    await session.flush()


async def cancel_booking(
    session: AsyncSession, booking: Booking, actor_id: int, *, by_client: bool
) -> None:
    if booking.status not in STATUSES_ACTIVE:
        raise BookingError("Эту заявку уже нельзя отменить")
    booking.status = BookingStatus.CANCELLED
    booking.slot_id = None
    _event(session, booking, "cancelled", actor_id, "client" if by_client else "admin")
    await session.flush()


async def complete_booking(session: AsyncSession, booking: Booking, actor_id: int) -> None:
    if booking.status != BookingStatus.CONFIRMED:
        raise BookingError("Выполнить можно только подтверждённую запись")
    booking.status = BookingStatus.COMPLETED
    booking.slot_id = None
    _event(session, booking, "completed", actor_id)
    await session.flush()


async def reschedule_booking(
    session: AsyncSession,
    booking: Booking,
    *,
    day: date,
    at: str,
    actor_id: int,
    slot_mode: bool,
) -> None:
    if booking.status not in STATUSES_ACTIVE:
        raise BookingError("Эту заявку уже нельзя перенести")

    old = f"{booking.preferred_date} {booking.preferred_time or ''}".strip()

    if slot_mode:
        slot = await _get_or_create_slot(session, day, at)
        existing = await session.scalar(
            select(Booking.id).where(
                Booking.slot_id == slot.id, Booking.id != booking.id
            )
        )
        if existing:
            raise SlotTakenError("Это время уже занято")
        booking.slot_id = slot.id

    booking.preferred_date = day
    booking.preferred_time = at
    booking.status = BookingStatus.PENDING
    booking.source = "reschedule"
    booking.reminded = False
    _event(session, booking, "rescheduled", actor_id, f"{old} -> {day} {at}")
    await session.flush()


async def overlapping_bookings(
    session: AsyncSession, day: date | None, at: str | None, exclude_id: int | None = None
) -> int:
    if day is None or at is None:
        return 0
    query = select(func.count(Booking.id)).where(
        Booking.preferred_date == day,
        Booking.preferred_time == at,
        Booking.status.in_(STATUSES_ACTIVE),
    )
    if exclude_id:
        query = query.where(Booking.id != exclude_id)
    value = await session.scalar(query)
    return int(value or 0)


async def confirmed_overlap(
    session: AsyncSession, day: date | None, at: str | None, exclude_id: int | None = None
) -> int:
    """Сколько уже подтверждённых записей стоит на это же время."""
    if day is None or at is None:
        return 0
    query = select(func.count(Booking.id)).where(
        Booking.preferred_date == day,
        Booking.preferred_time == at,
        Booking.status == BookingStatus.CONFIRMED,
    )
    if exclude_id:
        query = query.where(Booking.id != exclude_id)
    value = await session.scalar(query)
    return int(value or 0)


# ─────────────────────────── выборки ───────────────────────────


def _with_relations():
    return (
        selectinload(Booking.media),
        selectinload(Booking.user),
        selectinload(Booking.events),
    )


async def get_booking(session: AsyncSession, booking_id: int) -> Booking | None:
    return await session.scalar(
        select(Booking).where(Booking.id == booking_id).options(*_with_relations())
    )


async def user_bookings(session: AsyncSession, user_id: int, limit: int = 8) -> list[Booking]:
    result = await session.scalars(
        select(Booking)
        .where(Booking.user_id == user_id)
        .options(selectinload(Booking.media))
        .order_by(Booking.created_at.desc(), Booking.id.desc())
        .limit(limit)
    )
    return list(result)


async def pending_bookings(session: AsyncSession, limit: int = 10) -> list[Booking]:
    result = await session.scalars(
        select(Booking)
        .where(Booking.status == BookingStatus.PENDING)
        .options(selectinload(Booking.user))
        .order_by(Booking.created_at)
        .limit(limit)
    )
    return list(result)


async def all_bookings(session: AsyncSession, page: int, size: int = 8) -> tuple[list[Booking], int]:
    total = await session.scalar(select(func.count(Booking.id))) or 0
    result = await session.scalars(
        select(Booking)
        .options(selectinload(Booking.user))
        .order_by(Booking.created_at.desc(), Booking.id.desc())
        .offset(page * size)
        .limit(size)
    )
    return list(result), int(total)


async def count_by_status(session: AsyncSession, status: str) -> int:
    value = await session.scalar(select(func.count(Booking.id)).where(Booking.status == status))
    return int(value or 0)


# ─────────────────────────── напоминания ───────────────────────────


def reminder_due(booking: Booking, now: datetime | None = None) -> bool:
    if booking.status != BookingStatus.CONFIRMED or booking.reminded:
        return False
    if not booking.preferred_date or not booking.preferred_time:
        return False
    moment = slot_datetime(booking.preferred_date, booking.preferred_time)
    if moment is None:
        return False
    current = now or now_local()
    return moment - timedelta(hours=settings.reminder_hours) <= current < moment
