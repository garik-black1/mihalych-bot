from __future__ import annotations

import logging
from html import escape

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import settings
from app.db.models import Question, QuestionMedia, User
from app.keyboards import client as kb
from app.services import notify
from app.states import QuestionFlow
from app.utils import render, texts
from app.utils.media_input import extract_media
from app.utils.render import safe_answer

log = logging.getLogger(__name__)
router = Router(name="questions")


@router.callback_query(F.data == "ask")
async def ask_intro(cb: CallbackQuery, state: FSMContext, session: AsyncSession):
    await state.clear()
    await render.show_text(
        cb,
        session,
        texts.ask_intro(),
        kb.kb([kb.btn("✍️ Написать вопрос", "ask:start")], kb.nav_row()),
    )
    await safe_answer(cb)


@router.callback_query(F.data == "ask:start")
async def ask_start(cb: CallbackQuery, state: FSMContext, session: AsyncSession, db_user: User):
    await state.clear()
    await state.set_state(QuestionFlow.text)
    await state.update_data(
        chat_id=cb.message.chat.id,
        ui_msg_id=cb.message.message_id,
        media=[],
    )
    await render.show_text(
        cb,
        session,
        "<b>💬 Вопрос мастеру</b>\n"
        f"{texts.DIV}\n"
        "Опиши ситуацию своими словами. Можно приложить фото или видео "
        "на следующем шаге.",
        kb.kb([kb.btn("✖️ Отмена", "ask:cancel")], kb.nav_row()),
    )
    await safe_answer(cb)


@router.message(QuestionFlow.text)
async def ask_text(message: Message, state: FSMContext, session: AsyncSession):
    text = (message.text or "").strip()
    if len(text) < 3:
        await message.answer("Напиши вопрос текстом (хотя бы пару слов).")
        return
    await state.update_data(question_text=text[:1500])
    await state.set_state(QuestionFlow.media)
    data = await state.get_data()
    await render.render_text(
        message.bot,
        session,
        chat_id=data.get("chat_id") or message.chat.id,
        message_id=data.get("ui_msg_id"),
        text="<b>📎 Вложение</b>\n"
        f"{texts.DIV}\n"
        "Пришли фото или видео — или сразу отправь вопрос мастеру.",
        keyboard=kb.question_kb(),
    )


@router.message(QuestionFlow.media)
async def ask_media(message: Message, state: FSMContext, session: AsyncSession):
    kind, file_id = extract_media(message)
    if not file_id:
        await message.answer("Пришли фото/видео или нажми «Отправить мастеру».")
        return
    data = await state.get_data()
    media = list(data.get("media") or [])
    if len(media) >= settings.max_media_files:
        await message.answer("Больше файлов прикрепить нельзя. Нажми «Отправить мастеру».")
        return
    media.append({"file_id": file_id, "kind": kind})
    await state.update_data(media=media)

    message_id = data.get("ui_msg_id")
    chat_id = data.get("chat_id") or message.chat.id
    if message_id:
        await render.render_text(
            message.bot,
            session,
            chat_id=chat_id,
            message_id=message_id,
            text="<b>📎 Вложение</b>\n"
            f"{texts.DIV}\n"
            f"Принято файлов: <b>{len(media)}</b>\n"
            "Можно добавить ещё или отправить вопрос.",
            keyboard=kb.question_kb(),
        )


@router.callback_query(F.data == "ask:send")
async def ask_send(cb: CallbackQuery, state: FSMContext, session: AsyncSession, db_user: User):
    data = await state.get_data()
    if data.get("sending"):
        await safe_answer(cb, "Уже отправляю…")
        return
    text = (data.get("question_text") or "").strip()
    if not text:
        await safe_answer(cb, "Вопрос пустой", alert=True)
        return

    await state.update_data(sending=True)
    question = Question(user_id=db_user.id, text=text)
    session.add(question)
    await session.flush()
    for item in (data.get("media") or [])[: settings.max_media_files]:
        session.add(
            QuestionMedia(
                question_id=question.id,
                file_id=item["file_id"],
                kind=item.get("kind", "photo"),
            )
        )
    await session.commit()

    question = await session.scalar(
        select(Question)
        .where(Question.id == question.id)
        .options(selectinload(Question.user), selectinload(Question.media))
    )

    await render.show_photo(cb, session, "humor", texts.question_sent(), kb.success_kb())
    await state.clear()
    await safe_answer(cb, "Вопрос отправлен")
    if question:
        try:
            await notify.notify_admin_question(cb.bot, question)
        except Exception:
            log.exception("Не удалось отправить вопрос админу")


@router.callback_query(F.data == "ask:cancel")
async def ask_cancel(cb: CallbackQuery, state: FSMContext, session: AsyncSession, db_user: User):
    await state.clear()
    await render.show_photo(cb, session, "garage", texts.home(db_user.first_name), kb.main_menu())
    await safe_answer(cb, "Отменено")
