from __future__ import annotations

import asyncio
import logging

from aiogram import Bot
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.config import settings
from app.db.base import SessionLocal
from app.db.models import Booking, BookingStatus
from app.services import notify
from app.services.booking import reminder_due
from app.utils import texts

log = logging.getLogger(__name__)


async def process_reminders(bot: Bot) -> int:
    sent = 0
    async with SessionLocal() as session:
        bookings = await session.scalars(
            select(Booking)
            .where(
                Booking.status == BookingStatus.CONFIRMED,
                Booking.reminded.is_(False),
            )
            .options(selectinload(Booking.user))
        )
        for booking in bookings:
            if not reminder_due(booking):
                continue
            from app.keyboards.client import success_kb

            ok = await notify.notify_client(
                bot, booking.user.tg_id, texts.reminder(booking), success_kb()
            )
            if ok:
                booking.reminded = True
                sent += 1
        await session.commit()
    if sent:
        log.info("Отправлено напоминаний: %s", sent)
    return sent


async def reminder_worker(bot: Bot) -> None:
    interval = max(30, settings.reminder_interval_seconds)
    while True:
        try:
            await asyncio.sleep(interval)
            await process_reminders(bot)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Ошибка в цикле напоминаний")
