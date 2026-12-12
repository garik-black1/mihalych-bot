from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.models import User
from app.handlers.booking import common
from app.keyboards import client as kb
from app.services import catalog
from app.states import BookingFlow
from app.utils import render, texts, validators
from app.utils.media_input import extract_media
from app.utils.render import safe_answer

router = Router(name="booking")


@router.callback_query(F.data == "bk:start")
async def start_booking(cb: CallbackQuery, state: FSMContext, session: AsyncSession, db_user: User):
    await common.begin_flow(cb, state, db_user)
    services = await catalog.active_services(session)
    if not services:
        await render.show_text(
            cb,
            session,
            "<b>📅 Запись</b>\n"
            f"{texts.DIV}\n"
            "Каталог услуг пока не заполнен. Напиши мастеру — он подскажет, что делать.",
            kb.kb([kb.btn("💬 Задать вопрос", "ask")], kb.nav_row()),
        )
        await safe_answer(cb)
        return
    await common.wizard(
        cb, session, state, "hemi", texts.pick_service(), kb.booking_services_kb(services)
    )
    await safe_answer(cb)


@router.callback_query(F.data == "bk:consult")
async def consult(cb: CallbackQuery, state: FSMContext, session: AsyncSession):
    await state.update_data(
        service_id=None,
        service_title="Консультация",
        car=None,
        year=None,
        problem="",
        media=[],
        day=None,
        time=None,
        chat_id=cb.message.chat.id,
        ui_msg_id=cb.message.message_id,
    )
    await common.ask_car(cb, session, state)
    await safe_answer(cb)


@router.callback_query(F.data.regexp(r"^bk:svc:\d+$"))
async def choose_service(
    cb: CallbackQuery, state: FSMContext, session: AsyncSession
):
    service_id = int(cb.data.split(":")[2])
    service = await catalog.get_service(session, service_id)
    if service is None or not service.is_active:
        await safe_answer(cb, "Услуга недоступна. Выбери другую.", alert=True)
        return
    await state.update_data(
        service_id=service.id,
        service_title=service.title,
        car=None,
        year=None,
        problem="",
        media=[],
        day=None,
        time=None,
        chat_id=cb.message.chat.id,
        ui_msg_id=cb.message.message_id,
    )
    await common.ask_car(cb, session, state)
    await safe_answer(cb)


@router.message(BookingFlow.car)
async def car_step(message: Message, state: FSMContext, session: AsyncSession):
    car = validators.clean_car(message.text) if message.text else None
    if not car:
        await message.answer(
            "Напиши марку и модель текстом.\n<i>Например: BMW X5</i>"
        )
        return
    await state.update_data(car=car)
    await common.ask_year(message, session, state)


@router.message(BookingFlow.year)
async def year_step(message: Message, state: FSMContext, session: AsyncSession):
    try:
        year = validators.parse_year(message.text)
    except ValueError:
        await message.answer("Похоже, это не год. Напиши четыре цифры или нажми «Пропустить».")
        return
    await state.update_data(year=year)
    await common.ask_problem(message, session, state)


@router.callback_query(F.data == "bk:skip_year")
async def skip_year(cb: CallbackQuery, state: FSMContext, session: AsyncSession):
    await state.update_data(year=None)
    await common.ask_problem(cb, session, state)
    await safe_answer(cb)


@router.message(BookingFlow.problem)
async def problem_step(message: Message, state: FSMContext, session: AsyncSession):
    if not message.text:
        await message.answer("Опиши проблему текстом или нажми «Пропустить».")
        return
    await state.update_data(problem=validators.clean_problem(message.text))
    await common.ask_media(message, session, state)


@router.callback_query(F.data == "bk:skip_problem")
async def skip_problem(cb: CallbackQuery, state: FSMContext, session: AsyncSession):
    await state.update_data(problem="")
    await common.ask_media(cb, session, state)
    await safe_answer(cb)


@router.message(BookingFlow.media)
async def media_step(message: Message, state: FSMContext):
    kind, file_id = extract_media(message)
    if not file_id:
        await message.answer("Пришли фото или видео неисправности — или нажми «Готово» в карточке.")
        return

    data = await state.get_data()
    media = list(data.get("media") or [])
    if len(media) >= settings.max_media_files:
        await message.answer(
            f"Уже {settings.max_media_files} файлов — это максимум. Нажми «Готово»."
        )
        return
    media.append({"file_id": file_id, "kind": kind})
    await state.update_data(media=media)

    chat_id = data.get("chat_id") or message.chat.id
    message_id = data.get("ui_msg_id")
    if message_id:
        await render.update_caption(
            message.bot,
            chat_id,
            message_id,
            texts.ask_media(len(media), settings.max_media_files),
            kb.media_kb(),
        )


@router.callback_query(F.data == "bk:media_done")
async def media_done(cb: CallbackQuery, state: FSMContext, session: AsyncSession):
    await common.ask_date(cb, session, state)
    await safe_answer(cb)


@router.callback_query(F.data == "bk:media_skip")
async def media_skip(cb: CallbackQuery, state: FSMContext, session: AsyncSession):
    await state.update_data(media=[])
    await common.ask_date(cb, session, state)
    await safe_answer(cb)


@router.callback_query(F.data == "bk:back_car")
async def back_car(cb: CallbackQuery, state: FSMContext, session: AsyncSession):
    await common.ask_car(cb, session, state)
    await safe_answer(cb)


@router.callback_query(F.data == "bk:back_year")
async def back_year(cb: CallbackQuery, state: FSMContext, session: AsyncSession):
    await common.ask_year(cb, session, state)
    await safe_answer(cb)


@router.callback_query(F.data == "bk:back_problem")
async def back_problem(cb: CallbackQuery, state: FSMContext, session: AsyncSession):
    await common.ask_problem(cb, session, state)
    await safe_answer(cb)


@router.callback_query(F.data == "bk:back_date")
async def back_date(cb: CallbackQuery, state: FSMContext, session: AsyncSession):
    await common.ask_date(cb, session, state)
    await safe_answer(cb)


@router.callback_query(F.data == "bk:back_name")
async def back_name(cb: CallbackQuery, state: FSMContext, session: AsyncSession):
    await common.ask_name(cb, session, state)
    await safe_answer(cb)


@router.callback_query(F.data == "bk:cancel")
async def cancel_flow(cb: CallbackQuery, state: FSMContext, session: AsyncSession, db_user: User):
    await state.clear()
    from app.keyboards.client import main_menu

    await render.show_photo(cb, session, "garage", texts.home(db_user.first_name), main_menu())
    await safe_answer(cb, "Запись отменена")
