from datetime import timedelta

import pytest
from sqlalchemy import func, select

from app.db.models import BookingMedia, BookingStatus
from app.services import booking as svc
from app.utils.timeutil import now_local, slot_datetime, today_local

DAY_ONE = today_local() + timedelta(days=2)
DAY_TWO = today_local() + timedelta(days=3)


async def make_booking(
    session,
    user,
    *,
    day=DAY_ONE,
    at="10:00",
    slot=False,
    car="BMW X5",
    service=None,
):
    return await svc.create_booking(
        session,
        user,
        service=service,
        car=car,
        car_year=2018,
        problem="Посторонний звук при движении",
        day=day,
        at=at,
        name="Иван",
        phone="+79001234567",
        media=[{"file_id": "photo-file-id", "kind": "photo"}],
        slot_mode=slot,
    )


async def test_manual_booking_created(session, user):
    booking, created = await make_booking(session, user)
    assert created is True
    assert booking.status == BookingStatus.PENDING
    assert booking.code.startswith("M-")
    assert booking.service_title == "Консультация"

    media_count = await session.scalar(
        select(func.count(BookingMedia.id)).where(BookingMedia.booking_id == booking.id)
    )
    assert media_count == 1


async def test_duplicate_submission_reuses_booking(session, user):
    first, created = await make_booking(session, user)
    second, created_again = await make_booking(session, user)
    assert created is True
    assert created_again is False
    assert first.id == second.id


async def test_slot_cannot_be_booked_twice(session, user, second_user):
    first, created = await make_booking(session, user, day=DAY_ONE, at="11:00", slot=True)
    assert created is True
    assert first.slot_id is not None

    with pytest.raises(svc.SlotTakenError):
        await make_booking(session, second_user, day=DAY_ONE, at="11:00", slot=True)


async def test_cancel_frees_slot(session, user, second_user):
    first, _ = await make_booking(session, user, day=DAY_ONE, at="12:00", slot=True)
    await svc.cancel_booking(session, first, user.tg_id, by_client=True)
    await session.flush()

    second, created = await make_booking(
        session, second_user, day=DAY_ONE, at="12:00", slot=True
    )
    assert created is True
    assert second.slot_id is not None


async def test_status_transitions(session, user):
    booking, _ = await make_booking(session, user, day=DAY_ONE, at="13:00")
    await svc.confirm_booking(session, booking, actor_id=1)
    assert booking.status == BookingStatus.CONFIRMED

    with pytest.raises(svc.BookingError):
        await svc.reject_booking(session, booking, actor_id=1, reason="нет")

    await svc.complete_booking(session, booking, actor_id=1)
    assert booking.status == BookingStatus.COMPLETED


async def test_manual_confirm_blocks_double_booking(session, user, second_user):
    first, _ = await make_booking(session, user, day=DAY_ONE, at="17:00")
    second, _ = await make_booking(session, second_user, day=DAY_ONE, at="17:00")

    await svc.confirm_booking(session, first, actor_id=1)
    with pytest.raises(svc.BookingError):
        await svc.confirm_booking(session, second, actor_id=1)

    await svc.reject_booking(session, second, actor_id=1, reason="время занято")
    assert second.status == BookingStatus.REJECTED


async def test_reschedule_releases_old_slot(session, user, second_user):
    first, _ = await make_booking(session, user, day=DAY_ONE, at="14:00", slot=True)
    await svc.reschedule_booking(
        session,
        first,
        day=DAY_TWO,
        at="09:00",
        actor_id=user.tg_id,
        slot_mode=True,
    )
    assert first.preferred_date == DAY_TWO
    assert first.preferred_time == "09:00"
    assert first.status == BookingStatus.PENDING

    reopened, created = await make_booking(
        session, second_user, day=DAY_ONE, at="14:00", slot=True
    )
    assert created is True
    assert reopened.slot_id != first.slot_id


async def test_reminder_window(session, user):
    booking, _ = await make_booking(session, user, day=DAY_ONE, at="15:00")
    await svc.confirm_booking(session, booking, actor_id=1)
    moment = slot_datetime(booking.preferred_date, booking.preferred_time)

    assert svc.reminder_due(booking, now=moment - timedelta(hours=23)) is True
    assert svc.reminder_due(booking, now=moment - timedelta(hours=25)) is False
    assert svc.reminder_due(booking, now=now_local()) is False or moment - timedelta(
        hours=24
    ) <= now_local()

    booking.reminded = True
    assert svc.reminder_due(booking, now=moment - timedelta(hours=1)) is False


async def test_free_slots_hide_booked(session, user):
    slots_before = await svc.free_slots(session)
    assert slots_before, "Ожидались свободные слоты в следующие 14 дней"

    day = next(iter(slots_before))
    at = slots_before[day][0]
    await make_booking(session, user, day=day, at=at, slot=True)

    slots_after = await svc.free_slots(session)
    assert at not in slots_after.get(day, [])


async def test_overlap_detection_manual(session, user, second_user):
    first, _ = await make_booking(session, user, day=DAY_ONE, at="16:00")
    overlap = await svc.overlapping_bookings(
        session, first.preferred_date, first.preferred_time, exclude_id=first.id
    )
    assert overlap == 0

    await make_booking(session, second_user, day=DAY_ONE, at="16:00")
    overlap = await svc.overlapping_bookings(
        session, first.preferred_date, first.preferred_time, exclude_id=first.id
    )
    assert overlap == 1
