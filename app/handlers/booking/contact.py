from __future__ import annotations

import logging
from datetime import date

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import User
from app.handlers.booking import common
from app.keyboards import client as kb
from app.services import booking as booking_service
from app.services import catalog, notify, settings_store
from app.states import BookingFlow
from app.utils import render, texts, validators
from app.utils.render import safe_answer

log = logging.getLogger(__name__)
router = Router(name="booking_contact")


@router.message(BookingFlow.name)
async def name_step(message: Message, state: FSMContext, session: AsyncSession):
    name = validators.clean_name(message.text) if message.text else None
    if not name:
        await message.answer("Напиши имя текстом (2–50 символов).")
        return
    await state.update_data(name=name)
    await common.ask_phone(message, session, state)


@router.callback_query(F.data == "bk:name_tg")
async def name_from_tg(cb: CallbackQuery, state: FSMContext, session: AsyncSession):
    data = await state.get_data()
    name = data.get("suggested_name")
    if not name:
        await safe_answer(cb, "Не получилось взять имя — напиши его текстом", alert=True)
        return
    await state.update_data(name=name)
    await common.ask_phone(cb, session, state)
    await safe_answer(cb)


@router.message(BookingFlow.phone)
async def phone_step(message: Message, state: FSMContext, session: AsyncSession):
    phone = validators.normalize_phone(message.text) if message.text else None
    if not phone:
        await message.answer(
            "Не разобрал номер. Напиши в формате <b>+7 900 123-45-67</b>."
        )
        return
    await state.update_data(phone=phone)
    await common.show_confirm(message, session, state)


@router.callback_query(F.data == "bk:back_name")
async def back_name_step(cb: CallbackQuery, state: FSMContext, session: AsyncSession):
    await common.ask_name(cb, session, state)
    await safe_answer(cb)


@router.callback_query(BookingFlow.confirm, F.data == "bk:submit")
async def submit(cb: CallbackQuery, state: FSMContext, session: AsyncSession, db_user: User):
    data = await state.get_data()
    if data.get("submitting"):
        await safe_answer(cb, "Уже отправляю…")
        return

    if not data.get("name") or not data.get("phone") or not data.get("car"):
        await safe_answer(cb, "Не хватает данных — начнём заново", alert=True)
        await common.ask_car(cb, session, state)
        return

    await state.update_data(submitting=True)

    day = date.fromisoformat(data["day"]) if data.get("day") else None
    at = data.get("time")
    service = None
    if data.get("service_id"):
        service = await catalog.get_service(session, int(data["service_id"]))

    slot_mode = await settings_store.schedule_mode(session) == "slots"

    try:
        booking, created = await booking_service.create_booking(
            session,
            db_user,
            service=service,
            car=data["car"],
            car_year=data.get("year"),
            problem=data.get("problem", ""),
            day=day,
            at=at,
            name=data["name"],
            phone=data["phone"],
            media=data.get("media") or [],
            slot_mode=slot_mode,
        )
    except booking_service.SlotTakenError:
        await state.update_data(submitting=False)
        await safe_answer(cb, "Это время только что заняли. Выбери другое.", alert=True)
        await common.ask_date(cb, session, state)
        return
    except Exception:
        log.exception("Не удалось создать заявку")
        await state.update_data(submitting=False)
        await safe_answer(cb, texts.error_text(), alert=True)
        return

    await session.commit()
    loaded = await booking_service.get_booking(session, booking.id) or booking

    extra = ""
    if not created:
        extra = "\n\n<i>Похоже, эта заявка уже отправлена — она у мастера.</i>"

    await common.wizard(
        cb, session, state, "humor", texts.booking_success(loaded) + extra, kb.success_kb()
    )
    await state.clear()
    await safe_answer(cb, "Заявка отправлена")

    if created:
        overlap = 0
        if not slot_mode:
            overlap = await booking_service.overlapping_bookings(
                session, day, at, exclude_id=booking.id
            )
        try:
            await notify.notify_admin_booking(cb.bot, loaded, overlap=overlap)
        except Exception:
            log.exception("Не удалось уведомить администратора о заявке %s", booking.code)
