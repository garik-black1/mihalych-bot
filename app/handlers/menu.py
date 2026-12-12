from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import User
from app.keyboards import client as kb
from app.services import catalog, portfolio, settings_store
from app.utils import render, texts
from app.utils.render import safe_answer
from app.utils.validators import format_phone

router = Router(name="menu")


@router.callback_query(F.data == "home")
async def home(cb: CallbackQuery, session: AsyncSession, state: FSMContext, db_user: User):
    await state.clear()
    await render.show_photo(cb, session, "garage", texts.home(db_user.first_name), kb.main_menu())
    await safe_answer(cb)


@router.callback_query(F.data == "noop")
async def noop(cb: CallbackQuery):
    await safe_answer(cb)


@router.callback_query(F.data == "services")
async def services(cb: CallbackQuery, session: AsyncSession, state: FSMContext):
    await state.clear()
    categories = await catalog.active_categories(session)
    categories_count, services_count = await catalog.counters(session)
    await render.show_photo(
        cb,
        session,
        "hemi",
        texts.services_cover(categories_count, services_count),
        kb.services_kb(categories),
    )
    await safe_answer(cb)


@router.callback_query(F.data.regexp(r"^svc:cat:\d+$"))
async def category(cb: CallbackQuery, session: AsyncSession):
    category_id = int(cb.data.split(":")[2])
    category_model = await catalog.get_category(session, category_id)
    services_list = await catalog.services_by_category(session, category_id)
    if category_model is None:
        await safe_answer(cb, "Категория не найдена", alert=True)
        return
    if not services_list:
        await render.show_text(
            cb,
            session,
            f"<b>{texts.esc(category_model.title)}</b>\n{texts.DIV}\n"
            "В этой категории пока нет услуг.",
            kb.kb([kb.btn("‹ К категориям", "services")], kb.nav_row()),
        )
        await safe_answer(cb)
        return
    await render.show_photo(
        cb,
        session,
        "hemi",
        texts.category_screen(category_model.title, category_model.emoji),
        kb.category_kb(services_list, category_id),
    )
    await safe_answer(cb)


@router.callback_query(F.data.regexp(r"^svc:\d+$"))
async def service_detail(cb: CallbackQuery, session: AsyncSession):
    service_id = int(cb.data.split(":")[1])
    service_model = await catalog.get_service(session, service_id)
    if service_model is None or not service_model.is_active:
        await safe_answer(cb, "Услуга недоступна", alert=True)
        return
    category_model = await catalog.get_category(session, service_model.category_id)
    title = category_model.title if category_model else ""
    await render.show_photo(
        cb,
        session,
        service_model.photo_key or "assembly",
        texts.service_card(service_model, title),
        kb.service_kb(service_model),
    )
    await safe_answer(cb)


@router.callback_query(F.data.regexp(r"^works:\d+$"))
async def works(cb: CallbackQuery, session: AsyncSession):
    index = int(cb.data.split(":")[1])
    items = await portfolio.active_items(session)
    if not items:
        await render.show_text(
            cb,
            session,
            "<b>📸 НАШИ РАБОТЫ</b>\n"
            f"{texts.DIV}\n"
            "Галерея пока пустая. Мастер добавит фотографии в админке.",
            kb.kb([kb.btn("⌂ В меню", "home")]),
        )
        await safe_answer(cb)
        return

    index = max(0, min(index, len(items) - 1))
    item = items[index]
    await render.show_photo(
        cb,
        session,
        item.photo_key,
        texts.works_caption(item, index + 1, len(items)),
        kb.works_kb(index, len(items)),
        file_id=item.file_id if not item.photo_key else None,
    )
    await safe_answer(cb)


@router.callback_query(F.data == "reviews")
async def reviews(cb: CallbackQuery, session: AsyncSession):
    url = await settings_store.get_value(session, "reviews_url")
    await render.show_text(cb, session, texts.reviews(url), kb.reviews_kb(url))
    await safe_answer(cb)


@router.callback_query(F.data == "about")
async def about(cb: CallbackQuery, session: AsyncSession):
    text = await settings_store.get_value(session, "about_text")
    caption = texts.about(text)
    if len(caption) > 950:
        await render.show_text(cb, session, caption, kb.about_kb())
    else:
        await render.show_photo(cb, session, "mechanic", caption, kb.about_kb())
    await safe_answer(cb)


@router.callback_query(F.data == "contacts")
async def contacts(cb: CallbackQuery, session: AsyncSession):
    data = await settings_store.get_content(session)
    await render.show_text(
        cb,
        session,
        texts.contacts(data),
        kb.contacts_kb(
            data.get("contacts_map_url", ""),
            data.get("contacts_username", ""),
            data.get("contacts_phone", ""),
        ),
    )
    await safe_answer(cb)


@router.callback_query(F.data == "contacts:phone")
async def show_phone(cb: CallbackQuery, session: AsyncSession):
    data = await settings_store.get_content(session)
    phone = format_phone(data.get("contacts_phone"))
    await safe_answer(cb, phone if data.get("contacts_phone") else "Телефон пока не указан", alert=True)
