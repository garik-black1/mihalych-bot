from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.filters import IsAdmin
from app.keyboards import admin as akb
from app.services import portfolio
from app.states import AdminFlow
from app.utils import render, texts
from app.utils.render import safe_answer

router = Router(name="admin_portfolio")
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


async def _show_list(cb: CallbackQuery, session: AsyncSession, note: str = "") -> None:
    items = await portfolio.all_items(session)
    active = sum(1 for item in items if item.is_active)
    text = texts.admin_works(active)
    if note:
        text += f"\n\n{note}"
    await render.show_text(cb, session, text, akb.works_admin_kb(items))


@router.callback_query(F.data == "adm:works")
async def works_list(cb: CallbackQuery, session: AsyncSession, state: FSMContext):
    await state.clear()
    await _show_list(cb, session)
    await safe_answer(cb)


@router.callback_query(F.data == "adm:work_add")
async def work_add(cb: CallbackQuery, session: AsyncSession, state: FSMContext):
    await state.clear()
    await state.set_state(AdminFlow.portfolio_photo)
    await state.update_data(chat_id=cb.message.chat.id, ui_msg_id=cb.message.message_id)
    await render.show_text(
        cb,
        session,
        "<b>➕ Фото в галерею</b>\n"
        f"{texts.DIV}\n"
        "Пришли фотографию — она появится в «Наших работах» сразу после подписи.",
        akb.kb([akb.btn("‹ Отмена", "adm:works")]),
    )
    await safe_answer(cb)


@router.message(AdminFlow.portfolio_photo)
async def work_photo(message: Message, session: AsyncSession, state: FSMContext):
    if not message.photo:
        await message.answer("Нужна именно фотография (не файл и не видео).")
        return
    await state.update_data(file_id=message.photo[-1].file_id)
    await state.set_state(AdminFlow.portfolio_caption)
    data = await state.get_data()
    await render.render_text(
        message.bot,
        session,
        chat_id=int(data.get("chat_id") or message.chat.id),
        message_id=data.get("ui_msg_id"),
        text="<b>🖼 Подпись к фото</b>\n"
        f"{texts.DIV}\n"
        "Напиши короткое описание (до 200 символов).",
        keyboard=akb.kb(
            [akb.btn("Без подписи", "adm:work_caption_skip")],
            [akb.btn("‹ Отмена", "adm:works")],
        ),
    )


@router.callback_query(F.data == "adm:work_caption_skip")
async def work_caption_skip(cb: CallbackQuery, session: AsyncSession, state: FSMContext):
    data = await state.get_data()
    file_id = data.get("file_id")
    if not file_id:
        await safe_answer(cb, "Фото потерялось — пришли заново", alert=True)
        await state.clear()
        return
    await _create(cb, session, state, str(file_id), "Фото из мастерской")


@router.message(AdminFlow.portfolio_caption)
async def work_caption(message: Message, session: AsyncSession, state: FSMContext):
    data = await state.get_data()
    file_id = data.get("file_id")
    if not file_id:
        await state.clear()
        await message.answer("Фото потерялось — начни заново.")
        return
    caption = (message.text or "").strip()[:200] or "Фото из мастерской"
    await _create(message, session, state, str(file_id), caption)


async def _create(event, session: AsyncSession, state: FSMContext, file_id: str, caption: str) -> None:
    data = await state.get_data()
    item = await portfolio.create_item(session, file_id, caption)
    await state.clear()

    items = await portfolio.all_items(session)
    active = sum(1 for value in items if value.is_active)
    text = texts.admin_works(active) + f"\n\n✅ Фото добавлено: «{texts.esc(item.caption)}»"
    chat_id = int(
        data.get("chat_id")
        or (event.chat.id if isinstance(event, Message) else event.message.chat.id)
    )
    await render.render_text(
        event.bot,
        session,
        chat_id=chat_id,
        message_id=data.get("ui_msg_id"),
        text=text,
        keyboard=akb.works_admin_kb(items),
    )
    if isinstance(event, CallbackQuery):
        await safe_answer(event, "Фото добавлено")


@router.callback_query(F.data.regexp(r"^adm:work_toggle:\d+$"))
async def work_toggle(cb: CallbackQuery, session: AsyncSession):
    item_id = int(cb.data.split(":")[2])
    item = await portfolio.get_item(session, item_id)
    if item is None:
        await safe_answer(cb, "Фото не найдено", alert=True)
        return
    active = await portfolio.toggle_item(session, item)
    note = "✅ Фото снова в галерее." if active else "🚫 Фото скрыто из галереи."
    await _show_list(cb, session, note)
    await safe_answer(cb)


@router.callback_query(F.data.regexp(r"^adm:work_del:\d+$"))
async def work_delete(cb: CallbackQuery, session: AsyncSession):
    item_id = int(cb.data.split(":")[2])
    item = await portfolio.get_item(session, item_id)
    if item is None:
        await safe_answer(cb, "Фото не найдено", alert=True)
        return
    caption = item.caption
    await portfolio.delete_item(session, item)
    await _show_list(cb, session, f"🗑 Удалено: «{texts.esc(caption)}»")
    await safe_answer(cb, "Удалено")
