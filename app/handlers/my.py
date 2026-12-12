from __future__ import annotations

import logging
from datetime import date

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.models import Booking, BookingStatus, User
from app.keyboards import client as kb
from app.services import booking as booking_service
from app.services import notify, settings_store
from app.states import RescheduleFlow
from app.utils import render, texts
from app.utils.render import safe_answer
from app.utils.timeutil import parse_date_input, parse_hhmm, upcoming_days

log = logging.getLogger(__name__)
router = Router(name="my_bookings")


async def _own_booking(session: AsyncSession, db_user: User, booking_id: int) -> Booking | None:
    model = await booking_service.get_booking(session, booking_id)
    if model is None or model.user_id != db_user.id:
        return None
    return model


@router.callback_query(F.data == "my")
async def my_list(cb: CallbackQuery, session: AsyncSession, state: FSMContext, db_user: User):
    await state.clear()
    items = await booking_service.user_bookings(session, db_user.id)
    await render.show_text(cb, session, texts.my_bookings(items), kb.my_bookings_kb(items))
    await safe_answer(cb)


@router.callback_query(F.data.regexp(r"^my:\d+$"))
async def my_detail(cb: CallbackQuery, session: AsyncSession, db_user: User):
    booking_id = int(cb.data.split(":")[1])
    model = await _own_booking(session, db_user, booking_id)
    if model is None:
        await safe_answer(cb, "Заявка не найдена", alert=True)
        return
    await render.show_text(cb, session, texts.booking_detail(model), kb.booking_actions_kb(model))
    await safe_answer(cb)


@router.callback_query(F.data.regexp(r"^my:cancel:\d+$"))
async def cancel_ask(cb: CallbackQuery, session: AsyncSession, db_user: User):
    booking_id = int(cb.data.split(":")[2])
    model = await _own_booking(session, db_user, booking_id)
    if model is None:
        await safe_answer(cb, "Заявка не найдена", alert=True)
        return
    await render.show_text(cb, session, texts.cancel_confirm(model), kb.cancel_confirm_kb(model.id))
    await safe_answer(cb)


@router.callback_query(F.data.regexp(r"^my:cancel_yes:\d+$"))
async def cancel_yes(cb: CallbackQuery, session: AsyncSession, db_user: User):
    booking_id = int(cb.data.split(":")[2])
    model = await _own_booking(session, db_user, booking_id)
    if model is None:
        await safe_answer(cb, "Заявка не найдена", alert=True)
        return
    try:
        await booking_service.cancel_booking(
            session, model, db_user.tg_id, by_client=True
        )
    except booking_service.BookingError as exc:
        await safe_answer(cb, str(exc), alert=True)
        return

    await session.commit()
    model = await booking_service.get_booking(session, booking_id) or model
    await render.show_text(
        cb,
        session,
        texts.booking_detail(model),
        kb.booking_actions_kb(model),
    )
    await safe_answer(cb, "Запись отменена")
    try:
        await notify.notify_admin_client_cancelled(cb.bot, model)
    except Exception:
        log.exception("Не удалось уведомить админа об отмене %s", model.code)


@router.callback_query(F.data.regexp(r"^my:move:\d+$"))
async def move_start(cb: CallbackQuery, session: AsyncSession, state: FSMContext, db_user: User):
    booking_id = int(cb.data.split(":")[2])
    model = await _own_booking(session, db_user, booking_id)
    if model is None:
        await safe_answer(cb, "Заявка не найдена", alert=True)
        return

    slot_mode = await settings_store.schedule_mode(session) == "slots"
    free_slots: dict[str, list[str]] = {}
    if slot_mode:
        slots = await booking_service.free_slots(session)
        current_key = (
            model.preferred_date.isoformat() if model.preferred_date else None
        )
        if current_key and current_key in slots:
            slots[current_key] = list(
                dict.fromkeys(slots[current_key] + ([model.preferred_time] if model.preferred_time else []))
            )
        free_slots = {day.isoformat(): times for day, times in slots.items()}
        days = list(slots.keys())
        if not days:
            await safe_answer(cb, "Свободных мест нет — напиши мастеру", alert=True)
            return
    else:
        days = upcoming_days(min(14, settings.max_days_ahead))

    await state.set_state(RescheduleFlow.date)
    await state.update_data(
        booking_id=booking_id,
        chat_id=cb.message.chat.id,
        ui_msg_id=cb.message.message_id,
        free_slots=free_slots,
        slot_mode=slot_mode,
    )
    await render.show_text(
        cb,
        session,
        texts.reschedule_intro(model),
        kb.reschedule_date_kb(days, slot_mode=slot_mode),
    )
    await safe_answer(cb)


@router.callback_query(RescheduleFlow.date, F.data.startswith("mv:d:"))
async def move_date(cb: CallbackQuery, state: FSMContext, session: AsyncSession):
    suffix = cb.data.split(":", 2)[2]
    data = await state.get_data()
    slot_mode = bool(data.get("slot_mode"))

    if suffix == "other":
        await state.set_state(RescheduleFlow.date_custom)
        await render.show_text(
            cb,
            session,
            "<b>📅 Другая дата</b>\n"
            f"{texts.DIV}\n"
            "Напиши дату в формате <b>28.11</b>.",
            kb.kb([kb.btn("‹ К заявке", f"my:{data.get('booking_id')}")], kb.nav_row("my")),
        )
        await safe_answer(cb)
        return

    day = date.fromisoformat(suffix)
    if slot_mode and suffix not in (data.get("free_slots") or {}):
        await safe_answer(cb, "На этот день мест нет", alert=True)
        return

    options = (
        (data.get("free_slots") or {}).get(suffix, [])
        if slot_mode
        else booking_service_time_options()
    )
    if not options:
        await safe_answer(cb, "На этот день мест нет", alert=True)
        return

    await state.update_data(day=suffix)
    await state.set_state(RescheduleFlow.time)
    await render.show_text(
        cb,
        session,
        texts.ask_time(day, options, slot_mode),
        kb.reschedule_time_kb(
            options, slot_mode=slot_mode, booking_id=int(data["booking_id"])
        ),
    )
    await safe_answer(cb)


@router.message(RescheduleFlow.date_custom)
async def move_date_custom(message: Message, state: FSMContext, session: AsyncSession):
    data = await state.get_data()
    day = parse_date_input(message.text or "")
    if day is None:
        await message.answer("Не понял дату. Напиши так: <b>28.11</b> (в пределах трёх недель).")
        return
    options = booking_service_time_options()
    await state.update_data(day=day.isoformat())
    await state.set_state(RescheduleFlow.time)
    await render.render_text(
        message.bot,
        session,
        chat_id=int(data.get("chat_id") or message.chat.id),
        message_id=data.get("ui_msg_id"),
        text=texts.ask_time(day, options, False),
        keyboard=kb.reschedule_time_kb(
            options, slot_mode=False, booking_id=int(data["booking_id"])
        ),
    )


@router.callback_query(RescheduleFlow.time, F.data.startswith("mv:t:"))
async def move_time(cb: CallbackQuery, state: FSMContext, session: AsyncSession, db_user: User):
    suffix = cb.data.split(":", 2)[2]
    data = await state.get_data()
    day_raw = data.get("day")
    if not day_raw:
        await safe_answer(cb, "Сначала выбери день", alert=True)
        return

    if suffix == "other":
        await state.set_state(RescheduleFlow.time_custom)
        await render.show_text(
            cb,
            session,
            "<b>🕒 Другое время</b>\n"
            f"{texts.DIV}\n"
            "Напиши время в формате <b>15:30</b>.",
            kb.kb([kb.btn("‹ К заявке", f"my:{data.get('booking_id')}")], kb.nav_row("my")),
        )
        await safe_answer(cb)
        return

    await _finish_move(cb, state, session, db_user, date.fromisoformat(day_raw), suffix)


@router.message(RescheduleFlow.time_custom)
async def move_time_custom(message: Message, state: FSMContext, session: AsyncSession, db_user: User):
    parsed = parse_hhmm(message.text or "")
    if parsed is None:
        await message.answer("Не понял время. Напиши так: <b>15:30</b>.")
        return
    data = await state.get_data()
    day_raw = data.get("day")
    if not day_raw:
        await message.answer("Сначала выбери дату через «Перенести».")
        return
    await _finish_move(
        message, state, session, db_user, date.fromisoformat(day_raw), parsed.strftime("%H:%M")
    )


async def _finish_move(event, state: FSMContext, session: AsyncSession, db_user: User, day: date, at: str):
    data = await state.get_data()
    booking_id = int(data["booking_id"])
    model = await _own_booking(session, db_user, booking_id)
    if model is None:
        await state.clear()
        await render.show_text(event, session, "Заявка не найдена.", kb.kb([kb.btn("⌂ В меню", "home")]))
        return

    try:
        await booking_service.reschedule_booking(
            session,
            model,
            day=day,
            at=at,
            actor_id=db_user.tg_id,
            slot_mode=bool(data.get("slot_mode")),
        )
    except booking_service.SlotTakenError:
        if isinstance(event, CallbackQuery):
            await safe_answer(event, "Это время только что заняли", alert=True)
        else:
            await event.answer("Это время только что заняли. Выбери другое.")
        return
    except booking_service.BookingError as exc:
        await state.clear()
        await render.show_text(event, session, str(exc), kb.kb([kb.btn("⌂ В меню", "home")]))
        return

    await session.commit()
    model = await booking_service.get_booking(session, booking_id) or model
    await state.clear()
    await render.show_text(
        event,
        session,
        texts.client_rescheduled(model),
        kb.success_kb(),
    )
    if isinstance(event, CallbackQuery):
        await safe_answer(event, "Заявка на перенос отправлена")

    overlap = 0
    if not data.get("slot_mode"):
        overlap = await booking_service.confirmed_overlap(
            session, day, at, exclude_id=model.id
        )
    try:
        await notify.notify_admin_booking(
            event.bot, model, header="🔁 ЗАПРОС НА ПЕРЕНОС", overlap=overlap
        )
    except Exception:
        log.exception("Не удалось уведомить админа о переносе %s", model.code)


def booking_service_time_options() -> list[str]:
    from app.utils.timeutil import work_time_options

    return work_time_options()
