from __future__ import annotations

import logging
import math

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Booking, BookingStatus, Question
from app.filters import IsAdmin
from app.keyboards import admin as akb
from app.keyboards import client as ckb
from app.services import booking as booking_service
from app.services import notify
from app.services import stats as stats_service
from app.states import AdminFlow
from app.utils import render, texts
from app.utils.render import safe_answer
from app.utils.validators import format_phone

log = logging.getLogger(__name__)
router = Router(name="admin_panel")
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


async def _new_questions(session: AsyncSession) -> int:
    value = await session.scalar(
        select(func.count(Question.id)).where(Question.status == "new")
    )
    return int(value or 0)


async def _panel_payload(session: AsyncSession):
    pending = await booking_service.count_by_status(session, BookingStatus.PENDING)
    confirmed = await booking_service.count_by_status(session, BookingStatus.CONFIRMED)
    questions = await _new_questions(session)
    return texts.admin_panel(pending, confirmed, questions), akb.panel_kb(pending, questions)


async def _redraw_card(
    cb: CallbackQuery,
    session: AsyncSession,
    booking: Booking,
    suffix: str,
    *,
    header: str = "📋 ЗАЯВКА",
) -> None:
    text = texts.admin_booking_card(booking, header=header)
    if suffix:
        text += f"\n\n{suffix}"
    await render.show_text(cb, session, text, akb.booking_admin_kb(booking))


@router.message(Command("admin"))
async def admin_command(message: Message, session: AsyncSession):
    text, keyboard = await _panel_payload(session)
    await render.show_text(message, session, text, keyboard)


@router.callback_query(F.data == "adm:panel")
async def admin_panel(cb: CallbackQuery, session: AsyncSession, state: FSMContext):
    await state.clear()
    text, keyboard = await _panel_payload(session)
    await render.show_text(cb, session, text, keyboard)
    await safe_answer(cb)


@router.callback_query(F.data == "adm:stats")
async def admin_stats(cb: CallbackQuery, session: AsyncSession):
    data = await stats_service.collect(session)
    await render.show_text(
        cb, session, texts.admin_stats(data), akb.kb([akb.btn("‹ Панель", "adm:panel")])
    )
    await safe_answer(cb)


@router.callback_query(F.data == "adm:new")
async def admin_pending(cb: CallbackQuery, session: AsyncSession):
    items = await booking_service.pending_bookings(session)
    if not items:
        await render.show_text(
            cb,
            session,
            "<b>⏳ НОВЫЕ ЗАЯВКИ</b>\n"
            f"{texts.DIV}\n"
            "Новых заявок нет — всё обработано.",
            akb.kb([akb.btn("‹ Панель", "adm:panel")]),
        )
        await safe_answer(cb)
        return
    lines = "\n".join(texts.admin_booking_line(item) for item in items)
    await render.show_text(
        cb,
        session,
        "<b>⏳ НОВЫЕ ЗАЯВКИ</b>\n"
        f"{texts.DIV}\n"
        f"{lines}\n\n"
        "Нажми на заявку, чтобы открыть и подтвердить.",
        akb.pending_kb(items),
    )
    await safe_answer(cb)


@router.callback_query(F.data.startswith("adm:all:"))
async def admin_all(cb: CallbackQuery, session: AsyncSession):
    try:
        page = max(0, int(cb.data.split(":", 2)[2]))
    except (IndexError, ValueError):
        page = 0
    size = 8
    items, total = await booking_service.all_bookings(session, page, size)
    pages = max(1, math.ceil(total / size))
    if page >= pages:
        page = pages - 1
        items, total = await booking_service.all_bookings(session, page, size)

    header = texts.admin_list_header("📋 ВСЕ ЗАПИСИ", total, page, pages)
    lines = "\n".join(texts.admin_booking_line(item) for item in items) or "Записей нет."
    await render.show_text(
        cb,
        session,
        f"{header}\n{texts.DIV}\n{lines}",
        akb.all_bookings_kb(items, page, pages),
    )
    await safe_answer(cb)


@router.callback_query(F.data.regexp(r"^adm:booking:\d+$"))
async def admin_booking_detail(cb: CallbackQuery, session: AsyncSession):
    booking_id = int(cb.data.split(":")[2])
    model = await booking_service.get_booking(session, booking_id)
    if model is None:
        await safe_answer(cb, "Заявка не найдена", alert=True)
        return
    await _redraw_card(cb, session, model, "")
    await safe_answer(cb)


@router.callback_query(F.data.regexp(r"^adm:ok:\d+$"))
async def admin_confirm(cb: CallbackQuery, session: AsyncSession):
    booking_id = int(cb.data.split(":")[2])
    model = await booking_service.get_booking(session, booking_id)
    if model is None:
        await safe_answer(cb, "Заявка не найдена", alert=True)
        return
    try:
        await booking_service.confirm_booking(session, model, cb.from_user.id)
    except booking_service.BookingError as exc:
        await safe_answer(cb, str(exc), alert=True)
        return
    await session.commit()
    try:
        await notify.notify_client_confirmed(cb.bot, model)
    except Exception:
        log.exception("Не удалось уведомить клиента о подтверждении")
    await _redraw_card(cb, session, model, "✅ <b>Подтверждено.</b> Клиент уведомлён.")
    await safe_answer(cb, "Заявка подтверждена")


@router.callback_query(F.data.regexp(r"^adm:no:\d+$"))
async def admin_reject_start(cb: CallbackQuery, session: AsyncSession, state: FSMContext):
    booking_id = int(cb.data.split(":")[2])
    model = await booking_service.get_booking(session, booking_id)
    if model is None:
        await safe_answer(cb, "Заявка не найдена", alert=True)
        return
    await state.set_state(AdminFlow.reject_reason)
    await state.update_data(
        booking_id=booking_id,
        chat_id=cb.message.chat.id,
        ui_msg_id=cb.message.message_id,
    )
    await render.show_text(
        cb,
        session,
        f"<b>Отклонение заявки {texts.esc(model.code)}</b>\n"
        f"{texts.DIV}\n"
        "Напиши причину — клиент получит её в уведомлении.\n"
        "Можно пропустить.",
        akb.reject_kb(model.id),
    )
    await safe_answer(cb)


async def _apply_reject(
    bot,
    session: AsyncSession,
    actor_id: int,
    booking_id: int,
    reason: str,
    chat_id: int,
    message_id: int,
) -> bool:
    model = await booking_service.get_booking(session, booking_id)
    if model is None:
        return False
    try:
        await booking_service.reject_booking(session, model, actor_id, reason)
    except booking_service.BookingError:
        return False
    await session.commit()
    try:
        await notify.notify_client_rejected(bot, model)
    except Exception:
        log.exception("Не удалось уведомить клиента об отказе")

    text = texts.admin_booking_card(model, header="📋 ЗАЯВКА")
    text += "\n\n❌ <b>Отклонено.</b>"
    if reason:
        text += f"\nПричина: {texts.esc(reason)}"
    await render.render_text(
        bot,
        session,
        chat_id=chat_id,
        message_id=message_id,
        text=text,
        keyboard=akb.booking_admin_kb(model),
    )
    return True


@router.callback_query(F.data.regexp(r"^adm:no_skip:\d+$"))
async def admin_reject_skip(cb: CallbackQuery, session: AsyncSession, state: FSMContext):
    booking_id = int(cb.data.split(":")[2])
    data = await state.get_data()
    await state.clear()
    ok = await _apply_reject(
        cb.bot,
        session,
        cb.from_user.id,
        booking_id,
        "",
        data.get("chat_id") or cb.message.chat.id,
        data.get("ui_msg_id") or cb.message.message_id,
    )
    if ok:
        await safe_answer(cb, "Заявка отклонена")
    else:
        await safe_answer(cb, "Не получилось — открой заявку из панели", alert=True)


@router.message(AdminFlow.reject_reason)
async def admin_reject_reason(message: Message, session: AsyncSession, state: FSMContext):
    data = await state.get_data()
    booking_id = data.get("booking_id")
    if not booking_id:
        await state.clear()
        await message.answer("Не нашёл заявку — открой её из панели.")
        return

    ok = await _apply_reject(
        message.bot,
        session,
        message.from_user.id,
        int(booking_id),
        (message.text or "").strip()[:300],
        int(data.get("chat_id") or message.chat.id),
        int(data.get("ui_msg_id") or message.message_id),
    )
    await state.clear()
    if not ok:
        await message.answer("Не получилось отклонить — открой заявку из панели.")


@router.callback_query(F.data.regexp(r"^adm:done:\d+$"))
async def admin_complete(cb: CallbackQuery, session: AsyncSession):
    booking_id = int(cb.data.split(":")[2])
    model = await booking_service.get_booking(session, booking_id)
    if model is None:
        await safe_answer(cb, "Заявка не найдена", alert=True)
        return
    try:
        await booking_service.complete_booking(session, model, cb.from_user.id)
    except booking_service.BookingError as exc:
        await safe_answer(cb, str(exc), alert=True)
        return
    await session.commit()
    await _redraw_card(cb, session, model, "🏁 <b>Запись выполнена.</b>")
    await safe_answer(cb, "Отмечено как выполнено")


@router.callback_query(F.data.regexp(r"^adm:cancel:\d+$"))
async def admin_cancel(cb: CallbackQuery, session: AsyncSession):
    booking_id = int(cb.data.split(":")[2])
    model = await booking_service.get_booking(session, booking_id)
    if model is None:
        await safe_answer(cb, "Заявка не найдена", alert=True)
        return
    try:
        await booking_service.cancel_booking(
            session, model, cb.from_user.id, by_client=False
        )
    except booking_service.BookingError as exc:
        await safe_answer(cb, str(exc), alert=True)
        return
    await session.commit()
    try:
        await notify.notify_client_cancelled(cb.bot, model)
    except Exception:
        log.exception("Не удалось уведомить клиента об отмене")
    await _redraw_card(cb, session, model, "🚫 <b>Запись отменена.</b> Клиент уведомлён.")
    await safe_answer(cb, "Запись отменена")


@router.callback_query(F.data.regexp(r"^adm:contact:\d+$"))
async def admin_contact(cb: CallbackQuery, session: AsyncSession):
    booking_id = int(cb.data.split(":")[2])
    model = await booking_service.get_booking(session, booking_id)
    if model is None:
        await safe_answer(cb, "Заявка не найдена", alert=True)
        return
    user = model.user
    lines = [
        f"👤 <b>{texts.esc(model.client_name)}</b>",
        f"📞 {texts.esc(format_phone(model.client_phone))}",
    ]
    rows = []
    if user and user.username:
        lines.append(f"💬 @{texts.esc(user.username)}")
        rows.append([ckb.url_btn("Открыть чат", f"https://t.me/{user.username}")])
    rows.append([ckb.btn("📋 К заявке", f"adm:booking:{model.id}")])
    try:
        await cb.bot.send_message(
            chat_id=cb.from_user.id,
            text="\n".join(lines),
            reply_markup=ckb.kb(*rows),
        )
        await safe_answer(cb, "Контакты отправил в этот чат")
    except Exception:
        log.exception("Не удалось отправить контакты")
        await safe_answer(cb, "Не получилось отправить контакты", alert=True)
