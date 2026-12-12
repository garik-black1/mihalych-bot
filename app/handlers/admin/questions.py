from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import Question
from app.filters import IsAdmin
from app.keyboards import admin as akb
from app.states import AdminFlow  # noqa: F401  (состояния админки рядом)
from app.utils import render, texts
from app.utils.render import safe_answer

router = Router(name="admin_questions")
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


def _card(question: Question) -> str:
    user = question.user
    return texts.admin_question_card(
        question.id,
        name=(user.first_name if user else None) or "Клиент",
        username=user.username if user else None,
        phone=user.phone if user else None,
        text=question.text,
        media=len(question.media),
    )


@router.callback_query(F.data == "adm:questions")
async def questions_list(cb: CallbackQuery, session: AsyncSession):
    result = await session.scalars(
        select(Question)
        .options(selectinload(Question.user))
        .order_by(Question.created_at.desc())
        .limit(10)
    )
    items = list(result)
    if not items:
        await render.show_text(
            cb,
            session,
            "<b>❓ ВОПРОСЫ</b>\n" f"{texts.DIV}\n" "Вопросов пока не было.",
            akb.kb([akb.btn("‹ Панель", "adm:panel")]),
        )
        await safe_answer(cb)
        return

    lines = []
    for item in items:
        mark = "🆕" if item.status == "new" else "✅"
        lines.append(f"{mark} Q-{item.id:04d} · {texts.esc(item.text[:60])}")
    await render.show_text(
        cb,
        session,
        "<b>❓ ВОПРОСЫ</b>\n"
        f"{texts.DIV}\n"
        + "\n".join(lines)
        + "\n\nНажми на вопрос, чтобы открыть.",
        akb.questions_kb(items),
    )
    await safe_answer(cb)


@router.callback_query(F.data.regexp(r"^adm:q:\d+$"))
async def question_detail(cb: CallbackQuery, session: AsyncSession):
    question_id = int(cb.data.split(":")[2])
    question = await session.scalar(
        select(Question)
        .where(Question.id == question_id)
        .options(selectinload(Question.user), selectinload(Question.media))
    )
    if question is None:
        await safe_answer(cb, "Вопрос не найден", alert=True)
        return
    keyboard = (
        akb.question_admin_kb(question.id)
        if question.status == "new"
        else akb.kb([akb.btn("‹ Панель", "adm:panel")])
    )
    await render.show_text(cb, session, _card(question), keyboard)
    await safe_answer(cb)


@router.callback_query(F.data.regexp(r"^adm:qdone:\d+$"))
async def question_done(cb: CallbackQuery, session: AsyncSession):
    question_id = int(cb.data.split(":")[2])
    question = await session.scalar(
        select(Question)
        .where(Question.id == question_id)
        .options(selectinload(Question.user), selectinload(Question.media))
    )
    if question is None:
        await safe_answer(cb, "Вопрос не найден", alert=True)
        return
    if question.status == "new":
        from app.utils.timeutil import utcnow

        question.status = "answered"
        question.answered_at = utcnow()
        await session.flush()
    await render.show_text(
        cb,
        session,
        _card(question) + "\n\n✅ <b>Обработано.</b>",
        akb.kb([akb.btn("‹ Панель", "adm:panel")]),
    )
    await safe_answer(cb, "Отмечено")
