from __future__ import annotations

from datetime import date

from aiogram.types import CallbackQuery, Message
from aiogram.fsm.context import FSMContext
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.models import User
from app.keyboards import client as kb
from app.services import booking as booking_service
from app.services import settings_store
from app.states import BookingFlow
from app.utils import render, texts, validators
from app.utils.timeutil import upcoming_days, work_time_options

Event = Message | CallbackQuery


def event_bot(event: Event):
    return event.bot


def event_chat_id(event: Event) -> int:
    if isinstance(event, CallbackQuery) and event.message:
        return event.message.chat.id
    return event.chat.id


async def begin_flow(event: Event, state: FSMContext, db_user: User | None = None) -> None:
    await state.clear()
    suggested = validators.clean_name(db_user.first_name) if db_user and db_user.first_name else None
    await state.update_data(
        chat_id=event_chat_id(event),
        ui_msg_id=event.message.message_id if isinstance(event, CallbackQuery) and event.message else None,
        suggested_name=suggested,
    )


async def wizard(
    event: Event,
    session: AsyncSession,
    state: FSMContext,
    photo_key: str | None,
    caption: str,
    keyboard=None,
) -> Message | None:
    data = await state.get_data()
    chat_id = data.get("chat_id") or event_chat_id(event)
    message = await render.render_photo(
        event_bot(event),
        session,
        chat_id=chat_id,
        message_id=data.get("ui_msg_id"),
        photo_key=photo_key,
        caption=caption,
        keyboard=keyboard,
    )
    if message:
        await state.update_data(ui_msg_id=message.message_id, chat_id=message.chat.id)
    return message


def _day_from_data(data: dict) -> date | None:
    raw = data.get("day")
    if not raw:
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError:
        return None


async def ask_car(event: Event, session: AsyncSession, state: FSMContext) -> None:
    await state.set_state(BookingFlow.car)
    await wizard(event, session, state, "garage", texts.ask_car(), kb.back_only("bk:start"))


async def ask_year(event: Event, session: AsyncSession, state: FSMContext) -> None:
    data = await state.get_data()
    await state.set_state(BookingFlow.year)
    await wizard(
        event,
        session,
        state,
        "garage",
        texts.ask_year(data.get("car", "")),
        kb.skip_kb("bk:back_car", "bk:skip_year"),
    )


async def ask_problem(event: Event, session: AsyncSession, state: FSMContext) -> None:
    await state.set_state(BookingFlow.problem)
    await wizard(
        event,
        session,
        state,
        "mechanic",
        texts.ask_problem(),
        kb.skip_kb("bk:back_year", "bk:skip_problem"),
    )


async def ask_media(event: Event, session: AsyncSession, state: FSMContext) -> None:
    data = await state.get_data()
    media = data.get("media") or []
    await state.set_state(BookingFlow.media)
    await wizard(
        event,
        session,
        state,
        "assembly",
        texts.ask_media(len(media), settings.max_media_files),
        kb.media_kb(),
    )


async def ask_date(event: Event, session: AsyncSession, state: FSMContext) -> None:
    slot_mode = await settings_store.schedule_mode(session) == "slots"
    await state.set_state(BookingFlow.date)

    if slot_mode:
        slots = await booking_service.free_slots(session)
        if not slots:
            await state.clear()
            await render.show_photo(
                event,
                session,
                "garage",
                "<b>📅 Свободных мест пока нет</b>\n"
                f"{texts.DIV}\n"
                "Всё расписание занято. Напиши мастеру — подберём время вручную.",
                kb.kb(
                    [kb.btn("💬 Задать вопрос", "ask")],
                    [kb.btn("⌂ В меню", "home")],
                ),
            )
            return
        await state.update_data(
            free_slots={day.isoformat(): times for day, times in slots.items()}
        )
        days = list(slots.keys())
    else:
        await state.update_data(free_slots={})
        days = upcoming_days(min(14, settings.max_days_ahead))

    await wizard(event, session, state, "garage", texts.ask_date(slot_mode), kb.date_kb(days, slot_mode=slot_mode))


async def ask_time(
    event: Event, session: AsyncSession, state: FSMContext, day: date
) -> None:
    slot_mode = await settings_store.schedule_mode(session) == "slots"
    data = await state.get_data()

    if slot_mode:
        options = (data.get("free_slots") or {}).get(day.isoformat(), [])
        if not options:
            await ask_date(event, session, state)
            return
    else:
        options = work_time_options()

    await state.set_state(BookingFlow.time)
    await wizard(
        event,
        session,
        state,
        "garage",
        texts.ask_time(day, options, slot_mode),
        kb.time_kb(options, slot_mode=slot_mode),
    )


async def ask_name(event: Event, session: AsyncSession, state: FSMContext) -> None:
    data = await state.get_data()
    await state.set_state(BookingFlow.name)
    await wizard(
        event,
        session,
        state,
        "garage",
        texts.ask_name(),
        kb.name_kb(data.get("suggested_name")),
    )


async def ask_phone(event: Event, session: AsyncSession, state: FSMContext) -> None:
    await state.set_state(BookingFlow.phone)
    await wizard(
        event, session, state, "garage", texts.ask_phone(), kb.phone_kb()
    )


async def show_confirm(event: Event, session: AsyncSession, state: FSMContext) -> None:
    data = await state.get_data()
    day = _day_from_data(data)
    caption = texts.booking_summary(
        name=data.get("name", ""),
        phone=data.get("phone", ""),
        car=data.get("car", ""),
        car_year=data.get("year"),
        service_title=data.get("service_title") or "Консультация",
        day=day,
        at=data.get("time"),
        problem=data.get("problem", ""),
        media_count=len(data.get("media") or []),
    )
    await state.set_state(BookingFlow.confirm)
    await wizard(event, session, state, "garage", caption, kb.confirm_kb())
