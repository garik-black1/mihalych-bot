from __future__ import annotations

import logging

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import InlineKeyboardMarkup

from app.config import settings
from app.db.models import Booking, Question
from app.keyboards.admin import booking_admin_kb, question_admin_kb
from app.utils import texts

log = logging.getLogger(__name__)


def _targets() -> list[int]:
    targets = settings.admin_targets
    if not targets:
        log.warning("ADMIN_IDS/ADMIN_CHAT_ID не заданы — уведомление пропущено")
    return targets


async def _send_media(bot: Bot, chat_id: int, items) -> None:
    for item in items:
        try:
            if item.kind == "video":
                await bot.send_video(chat_id=chat_id, video=item.file_id)
            elif item.kind == "document":
                await bot.send_document(chat_id=chat_id, document=item.file_id)
            else:
                await bot.send_photo(chat_id=chat_id, photo=item.file_id)
        except TelegramBadRequest as exc:
            log.warning("Не удалось переслать вложение заявки: %s", exc)


async def notify_admins(
    bot: Bot, text: str, keyboard: InlineKeyboardMarkup | None = None
) -> None:
    for chat_id in _targets():
        try:
            await bot.send_message(
                chat_id=chat_id,
                text=text,
                reply_markup=keyboard,
                disable_web_page_preview=True,
            )
        except TelegramBadRequest as exc:
            log.error("Не удалось отправить сообщение админу %s: %s", chat_id, exc)


async def notify_admin_booking(
    bot: Bot, booking: Booking, *, header: str = "🔔 НОВАЯ ЗАЯВКА", overlap: int = 0
) -> None:
    text = texts.admin_booking_card(booking, header=header)
    if overlap:
        text += (
            f"\n\n⚠️ <b>На это время уже есть активная заявка ({overlap}).</b>\n"
            "Проверь расписание, прежде чем подтверждать."
        )
    keyboard = booking_admin_kb(booking)
    for chat_id in _targets():
        try:
            await bot.send_message(
                chat_id=chat_id,
                text=text,
                reply_markup=keyboard,
                disable_web_page_preview=True,
            )
            if booking.media:
                await _send_media(bot, chat_id, booking.media)
        except TelegramBadRequest as exc:
            log.error("Не удалось отправить заявку админу %s: %s", chat_id, exc)


async def notify_admin_question(bot: Bot, question: Question) -> None:
    user = question.user
    text = texts.admin_question_card(
        question.id,
        name=user.first_name or "Клиент",
        username=user.username,
        phone=user.phone,
        text=question.text,
        media=len(question.media),
    )
    for chat_id in _targets():
        try:
            await bot.send_message(chat_id=chat_id, text=text)
            if question.media:
                await _send_media(bot, chat_id, question.media)
        except TelegramBadRequest as exc:
            log.error("Не удалось отправить вопрос админу %s: %s", chat_id, exc)


async def notify_client(bot: Bot, tg_id: int, text: str, keyboard=None) -> bool:
    try:
        await bot.send_message(
            chat_id=tg_id,
            text=text,
            reply_markup=keyboard,
            disable_web_page_preview=True,
        )
        return True
    except TelegramBadRequest as exc:
        log.warning("Не удалось написать клиенту %s: %s", tg_id, exc)
        return False


async def notify_client_confirmed(bot: Bot, booking: Booking) -> None:
    from app.keyboards.client import success_kb

    await notify_client(bot, booking.user.tg_id, texts.client_confirmed(booking), success_kb())


async def notify_client_rejected(bot: Bot, booking: Booking) -> None:
    from app.keyboards.client import success_kb

    await notify_client(bot, booking.user.tg_id, texts.client_rejected(booking), success_kb())


async def notify_client_cancelled(bot: Bot, booking: Booking) -> None:
    from app.keyboards.client import success_kb

    await notify_client(bot, booking.user.tg_id, texts.client_cancelled(booking), success_kb())


async def notify_client_rescheduled(bot: Bot, booking: Booking) -> None:
    from app.keyboards.client import success_kb

    await notify_client(bot, booking.user.tg_id, texts.client_rescheduled(booking), success_kb())


async def notify_admin_client_cancelled(bot: Bot, booking: Booking) -> None:
    await notify_admins(bot, texts.admin_client_cancelled(booking))
