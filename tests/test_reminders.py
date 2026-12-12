from __future__ import annotations

from datetime import timedelta

from app.db.models import Booking, User
from app.services import booking as svc
from app.services.scheduler import process_reminders
from app.utils.timeutil import now_local
from tests.fake_telegram import FakeBot


async def test_reminder_sent_once(env, monkeypatch):
    maker, _, _, _ = env
    monkeypatch.setattr("app.services.scheduler.SessionLocal", maker)
    bot = FakeBot()

    moment = now_local() + timedelta(hours=2)

    async with maker() as session:
        user = User(tg_id=777, username="reminder", first_name="Олег")
        session.add(user)
        await session.flush()
        booking, created = await svc.create_booking(
            session,
            user,
            service=None,
            car="Kia Rio",
            car_year=2020,
            problem="",
            day=moment.date(),
            at=moment.strftime("%H:%M"),
            name="Олег",
            phone="+79001112233",
            media=[],
            slot_mode=False,
        )
        assert created is True
        await svc.confirm_booking(session, booking, actor_id=900)
        await session.commit()
        booking_id = booking.id

    assert await process_reminders(bot) == 1
    assert bot.has("НАПОМИНАНИЕ")

    async with maker() as session:
        assert (await session.get(Booking, booking_id)).reminded is True

    # Повторно не отправляем
    assert await process_reminders(bot) == 0
