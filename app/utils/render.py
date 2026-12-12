from __future__ import annotations

import logging

from aiogram import Bot
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import (
    CallbackQuery,
    FSInputFile,
    InlineKeyboardMarkup,
    InputMediaPhoto,
    Message,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.services import media as media_cache
from app.utils.photos import PHOTOS

log = logging.getLogger(__name__)

Event = Message | CallbackQuery


def _chat_id(event: Event) -> int:
    if isinstance(event, CallbackQuery):
        if event.message is None:
            raise RuntimeError("callback without message")
        return event.message.chat.id
    return event.chat.id


async def _safe_delete(bot: Bot, chat_id: int, message_id: int) -> None:
    try:
        await bot.delete_message(chat_id=chat_id, message_id=message_id)
    except TelegramBadRequest:
        pass


async def render_photo(
    bot: Bot,
    session: AsyncSession,
    *,
    chat_id: int,
    caption: str,
    keyboard: InlineKeyboardMarkup | None = None,
    photo_key: str | None = None,
    file_id: str | None = None,
    message_id: int | None = None,
    existing: Message | None = None,
) -> Message | None:
    """Показывает фото-экран: правит сообщение message_id либо отправляет новое."""
    path = PHOTOS.get(photo_key or "")
    cached = file_id or (
        await media_cache.cached_file_id(session, photo_key) if photo_key else None
    )

    if message_id:
        for attempt in range(2):
            source = cached or (FSInputFile(path) if path and path.exists() else None)
            if source is None:
                return await render_text(
                    bot,
                    session,
                    chat_id=chat_id,
                    text=caption,
                    keyboard=keyboard,
                    message_id=message_id,
                    existing=existing,
                )
            try:
                edited = await bot.edit_message_media(
                    chat_id=chat_id,
                    message_id=message_id,
                    media=InputMediaPhoto(
                        media=source, caption=caption, parse_mode=ParseMode.HTML
                    ),
                    reply_markup=keyboard,
                )
            except TelegramBadRequest as exc:
                error = str(exc).lower()
                if "message is not modified" in error:
                    return existing
                if "file_id" in error or "wrong file" in error or "file reference" in error:
                    if photo_key:
                        await media_cache.forget_file_id(session, photo_key)
                        cached = None
                    else:
                        cached = None
                    if attempt == 0:
                        continue
                if (
                    "no media" in error
                    or "there is no" in error
                    or "can't be edited" in error
                    or "message to edit not found" in error
                ):
                    await _safe_delete(bot, chat_id, message_id)
                    message_id = None
                    break
                log.warning("edit_message_media failed: %s", exc)
                message_id = None
                break
            else:
                if edited.photo and photo_key:
                    await media_cache.remember_file_id(
                        session, photo_key, edited.photo[-1].file_id
                    )
                return edited

    if cached:
        try:
            sent = await bot.send_photo(
                chat_id=chat_id,
                photo=cached,
                caption=caption,
                parse_mode=ParseMode.HTML,
                reply_markup=keyboard,
            )
            return sent
        except TelegramBadRequest as exc:
            log.info("cached photo %s rejected: %s", photo_key, exc)
            if photo_key:
                await media_cache.forget_file_id(session, photo_key)

    if path and path.exists():
        sent = await bot.send_photo(
            chat_id=chat_id,
            photo=FSInputFile(path),
            caption=caption,
            parse_mode=ParseMode.HTML,
            reply_markup=keyboard,
        )
        if photo_key and sent.photo:
            await media_cache.remember_file_id(session, photo_key, sent.photo[-1].file_id)
        return sent

    return await render_text(
        bot,
        session,
        chat_id=chat_id,
        text=caption,
        keyboard=keyboard,
        message_id=None,
    )


async def render_text(
    bot: Bot,
    session: AsyncSession,
    *,
    chat_id: int,
    text: str,
    keyboard: InlineKeyboardMarkup | None = None,
    message_id: int | None = None,
    existing: Message | None = None,
) -> Message | None:
    if message_id:
        try:
            return await bot.edit_message_text(
                chat_id=chat_id,
                message_id=message_id,
                text=text,
                parse_mode=ParseMode.HTML,
                reply_markup=keyboard,
                disable_web_page_preview=True,
            )
        except TelegramBadRequest as exc:
            error = str(exc).lower()
            if "message is not modified" in error:
                return existing
            if (
                "there is no text" in error
                or "can't be edited" in error
                or "message to edit not found" in error
            ):
                await _safe_delete(bot, chat_id, message_id)
            else:
                log.warning("edit_message_text failed, sending new: %s", exc)

    return await bot.send_message(
        chat_id=chat_id,
        text=text,
        parse_mode=ParseMode.HTML,
        reply_markup=keyboard,
        disable_web_page_preview=True,
    )


async def show_photo(
    event: Event,
    session: AsyncSession,
    photo_key: str | None,
    caption: str,
    keyboard: InlineKeyboardMarkup | None = None,
    *,
    file_id: str | None = None,
) -> Message | None:
    if isinstance(event, CallbackQuery) and event.message:
        return await render_photo(
            event.bot,
            session,
            chat_id=event.message.chat.id,
            message_id=event.message.message_id,
            existing=event.message,
            photo_key=photo_key,
            file_id=file_id,
            caption=caption,
            keyboard=keyboard,
        )
    return await render_photo(
        event.bot,
        session,
        chat_id=_chat_id(event),
        photo_key=photo_key,
        file_id=file_id,
        caption=caption,
        keyboard=keyboard,
    )


async def show_text(
    event: Event,
    session: AsyncSession,
    text: str,
    keyboard: InlineKeyboardMarkup | None = None,
) -> Message | None:
    if isinstance(event, CallbackQuery) and event.message:
        return await render_text(
            event.bot,
            session,
            chat_id=event.message.chat.id,
            message_id=event.message.message_id,
            existing=event.message,
            text=text,
            keyboard=keyboard,
        )
    return await render_text(
        event.bot,
        session,
        chat_id=_chat_id(event),
        text=text,
        keyboard=keyboard,
    )


async def update_caption(
    bot: Bot,
    chat_id: int,
    message_id: int,
    caption: str,
    keyboard: InlineKeyboardMarkup | None = None,
) -> None:
    try:
        await bot.edit_message_caption(
            chat_id=chat_id,
            message_id=message_id,
            caption=caption,
            parse_mode=ParseMode.HTML,
            reply_markup=keyboard,
        )
    except TelegramBadRequest as exc:
        if "message is not modified" not in str(exc).lower():
            log.debug("edit_message_caption failed: %s", exc)


async def safe_answer(
    callback: CallbackQuery, text: str | None = None, alert: bool = False
) -> None:
    try:
        await callback.answer(text=text, show_alert=alert)
    except TelegramBadRequest:
        pass
