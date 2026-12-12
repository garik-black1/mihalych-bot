from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.filters import IsAdmin
from app.keyboards import admin as akb
from app.services import catalog
from app.states import AdminFlow
from app.utils import render, texts
from app.utils.render import safe_answer

router = Router(name="admin_services")
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


async def _show_list(cb: CallbackQuery, session: AsyncSession, note: str = "") -> None:
    services = await catalog.all_services(session)
    active = sum(1 for item in services if item.is_active)
    text = texts.admin_services(active, len(services) - active)
    if note:
        text += f"\n\n{note}"
    await render.show_text(cb, session, text, akb.services_admin_kb(services))


@router.callback_query(F.data == "adm:svc")
async def services_list(cb: CallbackQuery, session: AsyncSession, state: FSMContext):
    await state.clear()
    await _show_list(cb, session)
    await safe_answer(cb)


@router.callback_query(F.data.regexp(r"^adm:svc_toggle:\d+$"))
async def service_toggle(cb: CallbackQuery, session: AsyncSession):
    service_id = int(cb.data.split(":")[2])
    service = await catalog.get_service(session, service_id)
    if service is None:
        await safe_answer(cb, "Услуга не найдена", alert=True)
        return
    active = await catalog.toggle_service(session, service)
    note = (
        f"✅ «{texts.esc(service.title)}» снова видна клиентам."
        if active
        else f"🚫 «{texts.esc(service.title)}» скрыта от клиентов."
    )
    await _show_list(cb, session, note)
    await safe_answer(cb)


@router.callback_query(F.data.regexp(r"^adm:svc_price:\d+$"))
async def price_start(cb: CallbackQuery, session: AsyncSession, state: FSMContext):
    service_id = int(cb.data.split(":")[2])
    service = await catalog.get_service(session, service_id)
    if service is None:
        await safe_answer(cb, "Услуга не найдена", alert=True)
        return
    await state.set_state(AdminFlow.price_edit)
    await state.update_data(
        service_id=service_id,
        chat_id=cb.message.chat.id,
        ui_msg_id=cb.message.message_id,
    )
    await render.show_text(
        cb,
        session,
        f"<b>💰 Цена услуги</b>\n"
        f"{texts.DIV}\n"
        f"«{texts.esc(service.title)}»\n"
        f"Сейчас: <b>{texts.esc(service.price_text)}</b>\n\n"
        "Пришли новую цену текстом. Можно указать «от 2 000 ₽» или "
        "«Цена уточняется».",
        akb.kb(
            [akb.btn("Сбросить", f"adm:svc_price_reset:{service_id}")],
            [akb.btn("‹ К услугам", "adm:svc")],
        ),
    )
    await safe_answer(cb)


@router.callback_query(F.data.regexp(r"^adm:svc_price_reset:\d+$"))
async def price_reset(cb: CallbackQuery, session: AsyncSession, state: FSMContext):
    service_id = int(cb.data.split(":")[2])
    service = await catalog.get_service(session, service_id)
    await state.clear()
    if service is None:
        await safe_answer(cb, "Услуга не найдена", alert=True)
        return
    await catalog.set_service_price(session, service, "Цена уточняется")
    await _show_list(cb, session, "💰 Цена сброшена на «Цена уточняется».")
    await safe_answer(cb)


@router.message(AdminFlow.price_edit)
async def price_save(message: Message, session: AsyncSession, state: FSMContext):
    data = await state.get_data()
    service_id = data.get("service_id")
    if not service_id:
        await state.clear()
        await message.answer("Не нашёл услугу — открой её из панели.")
        return
    service = await catalog.get_service(session, int(service_id))
    if service is None:
        await state.clear()
        await message.answer("Услуга не найдена.")
        return

    value = (message.text or "").strip()[:80] or "Цена уточняется"
    await catalog.set_service_price(session, service, value)
    await state.clear()

    services = await catalog.all_services(session)
    active = sum(1 for item in services if item.is_active)
    text = texts.admin_services(active, len(services) - active)
    text += f"\n\n✅ Цена «{texts.esc(service.title)}»: <b>{texts.esc(service.price_text)}</b>"
    await render.render_text(
        message.bot,
        session,
        chat_id=int(data.get("chat_id") or message.chat.id),
        message_id=data.get("ui_msg_id"),
        text=text,
        keyboard=akb.services_admin_kb(services),
    )


@router.callback_query(F.data == "adm:svc_add")
async def service_add_start(cb: CallbackQuery, session: AsyncSession, state: FSMContext):
    categories = await catalog.all_categories(session)
    if not categories:
        await safe_answer(cb, "Сначала нужна хотя бы одна категория", alert=True)
        return
    await state.clear()
    await render.show_text(
        cb,
        session,
        "<b>➕ Новая услуга</b>\n"
        f"{texts.DIV}\n"
        "Выбери категорию.",
        akb.service_categories_kb(categories),
    )
    await safe_answer(cb)


@router.callback_query(F.data.regexp(r"^adm:svc_newcat:\d+$"))
async def service_add_category(cb: CallbackQuery, session: AsyncSession, state: FSMContext):
    category_id = int(cb.data.split(":")[2])
    category = await catalog.get_category(session, category_id)
    if category is None:
        await safe_answer(cb, "Категория не найдена", alert=True)
        return
    await state.set_state(AdminFlow.service_title)
    await state.update_data(
        category_id=category_id,
        chat_id=cb.message.chat.id,
        ui_msg_id=cb.message.message_id,
    )
    await render.show_text(
        cb,
        session,
        f"<b>➕ Новая услуга</b>\n"
        f"{texts.DIV}\n"
        f"Категория: {texts.esc(category.title)}\n\n"
        "1/3 · Название услуги (до 120 символов).",
        akb.kb([akb.btn("‹ Отмена", "adm:svc")]),
    )
    await safe_answer(cb)


@router.message(AdminFlow.service_title)
async def service_add_title(message: Message, state: FSMContext, session: AsyncSession):
    title = (message.text or "").strip()[:120]
    if len(title) < 3:
        await message.answer("Название слишком короткое — напиши чуть подробнее.")
        return
    await state.update_data(service_title=title)
    await state.set_state(AdminFlow.service_description)
    data = await state.get_data()
    await render.render_text(
        message.bot,
        session,
        chat_id=int(data.get("chat_id") or message.chat.id),
        message_id=data.get("ui_msg_id"),
        text=f"<b>➕ {texts.esc(title)}</b>\n"
        f"{texts.DIV}\n"
        "2/3 · Короткое описание для клиента.\n"
        "<i>Можно пропустить.</i>",
        keyboard=akb.kb(
            [akb.btn("⏭ Пропустить", "adm:svc_skip_desc")],
            [akb.btn("‹ Отмена", "adm:svc")],
        ),
    )


@router.callback_query(F.data == "adm:svc_skip_desc")
async def service_add_skip_desc(cb: CallbackQuery, state: FSMContext, session: AsyncSession):
    await state.update_data(service_description="")
    await _ask_price(cb, state, session)
    await safe_answer(cb)


@router.message(AdminFlow.service_description)
async def service_add_description(message: Message, state: FSMContext, session: AsyncSession):
    await state.update_data(service_description=(message.text or "").strip()[:400])
    await _ask_price(message, state, session)


async def _ask_price(event, state: FSMContext, session: AsyncSession) -> None:
    await state.set_state(AdminFlow.service_price)
    data = await state.get_data()
    await render.render_text(
        event.bot,
        session,
        chat_id=int(data.get("chat_id") or (event.chat.id if isinstance(event, Message) else event.message.chat.id)),
        message_id=data.get("ui_msg_id"),
        text="<b>💰 Цена</b>\n"
        f"{texts.DIV}\n"
        "3/3 · Стоимость услуги или оставь «Цена уточняется».",
        keyboard=akb.kb(
            [akb.btn("💰 Цена уточняется", "adm:svc_skip_price")],
            [akb.btn("‹ Отмена", "adm:svc")],
        ),
    )


@router.callback_query(F.data == "adm:svc_skip_price")
async def service_add_skip_price(cb: CallbackQuery, state: FSMContext, session: AsyncSession):
    await _create_service(cb, state, session, "Цена уточняется")


@router.message(AdminFlow.service_price)
async def service_add_price(message: Message, state: FSMContext, session: AsyncSession):
    await _create_service(message, state, session, (message.text or "").strip()[:80])


async def _create_service(event, state: FSMContext, session: AsyncSession, price: str) -> None:
    data = await state.get_data()
    category_id = data.get("category_id")
    title = data.get("service_title")
    if not category_id or not title:
        await state.clear()
        text = "Не хватает данных — начни заново."
        keyboard = akb.kb([akb.btn("‹ К услугам", "adm:svc")])
    else:
        await catalog.create_service(
            session,
            category_id=int(category_id),
            title=str(title),
            description=str(data.get("service_description") or ""),
            price_text=price or "Цена уточняется",
        )
        await state.clear()
        services = await catalog.all_services(session)
        active = sum(1 for item in services if item.is_active)
        text = texts.admin_services(active, len(services) - active)
        text += f"\n\n✅ Услуга «{texts.esc(title)}» добавлена."
        keyboard = akb.services_admin_kb(services)

    chat_id = int(data.get("chat_id") or (event.chat.id if isinstance(event, Message) else event.message.chat.id))
    await render.render_text(
        event.bot,
        session,
        chat_id=chat_id,
        message_id=data.get("ui_msg_id"),
        text=text,
        keyboard=keyboard,
    )
    if isinstance(event, CallbackQuery):
        await safe_answer(event, "Готово")
