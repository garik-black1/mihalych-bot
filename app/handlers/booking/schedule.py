from __future__ import annotations

from datetime import date, timedelta

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.handlers.booking import common
from app.keyboards import client as kb
from app.services import settings_store
from app.states import BookingFlow
from app.utils import render, texts
from app.utils.render import safe_answer
from app.utils.timeutil import parse_date_input, parse_hhmm, today_local

router = Router(name="booking_schedule")


@router.callback_query(BookingFlow.date, F.data.startswith("bk:d:"))
async def choose_date(cb: CallbackQuery, state: FSMContext, session: AsyncSession):
    suffix = cb.data.split(":", 2)[2]
    data = await state.get_data()

    if suffix == "asap":
        await state.update_data(day=None, time=None)
        await common.ask_name(cb, session, state)
        await safe_answer(cb)
        return

    if suffix == "other":
        await state.set_state(BookingFlow.date_custom)
        await common.wizard(
            cb,
            session,
            state,
            "garage",
            "<b>📅 Другая дата</b>\n"
            f"{texts.DIV}\n"
            "Напиши дату в формате <b>28.11</b> или <b>28.11.2026</b>.",
            kb.back_only("bk:back_date"),
        )
        await safe_answer(cb)
        return

    try:
        day = date.fromisoformat(suffix)
    except ValueError:
        await safe_answer(cb, "Не получилось разобрать дату", alert=True)
        return

    if day < today_local() or day > today_local() + timedelta(days=settings.max_days_ahead):
        await safe_answer(cb, "Эта дата вне доступного диапазона", alert=True)
        return

    if await settings_store.schedule_mode(session) == "slots":
        if suffix not in (data.get("free_slots") or {}):
            await safe_answer(cb, "На этот день мест уже нет", alert=True)
            return

    await state.update_data(day=day.isoformat())
    await common.ask_time(cb, session, state, day)
    await safe_answer(cb)


@router.message(BookingFlow.date_custom)
async def custom_date(message: Message, state: FSMContext, session: AsyncSession):
    day = parse_date_input(message.text or "")
    if day is None:
        await message.answer(
            "Не понял дату или она слишком далеко. "
            "Напиши так: <b>28.11</b> (в пределах трёх недель)."
        )
        return
    await state.update_data(day=day.isoformat())
    await common.ask_time(message, session, state, day)


@router.callback_query(BookingFlow.time, F.data.startswith("bk:t:"))
async def choose_time(cb: CallbackQuery, state: FSMContext, session: AsyncSession):
    suffix = cb.data.split(":", 2)[2]
    data = await state.get_data()
    day_raw = data.get("day")

    if suffix == "other":
        await state.set_state(BookingFlow.time_custom)
        await common.wizard(
            cb,
            session,
            state,
            "garage",
            "<b>🕒 Другое время</b>\n"
            f"{texts.DIV}\n"
            "Напиши удобное время в формате <b>15:30</b>.",
            kb.back_only("bk:back_time"),
        )
        await safe_answer(cb)
        return

    parsed = parse_hhmm(suffix)
    if parsed is None:
        await safe_answer(cb, "Некорректное время", alert=True)
        return

    if await settings_store.schedule_mode(session) == "slots":
        free = (data.get("free_slots") or {}).get(day_raw or "", [])
        if suffix not in free:
            await safe_answer(cb, "Это время уже заняли", alert=True)
            await common.ask_time(cb, session, state, date.fromisoformat(day_raw))
            return

    await state.update_data(time=suffix)
    await common.ask_name(cb, session, state)
    await safe_answer(cb)


@router.callback_query(F.data == "bk:back_time")
async def back_time(cb: CallbackQuery, state: FSMContext, session: AsyncSession):
    data = await state.get_data()
    raw = data.get("day")
    if not raw:
        await common.ask_date(cb, session, state)
    else:
        await common.ask_time(cb, session, state, date.fromisoformat(raw))
    await safe_answer(cb)


@router.message(BookingFlow.time_custom)
async def custom_time(message: Message, state: FSMContext, session: AsyncSession):
    parsed = parse_hhmm(message.text or "")
    if parsed is None:
        await message.answer("Не понял время. Напиши так: <b>15:30</b>.")
        return
    value = parsed.strftime("%H:%M")
    await state.update_data(time=value)
    await common.ask_name(message, session, state)
