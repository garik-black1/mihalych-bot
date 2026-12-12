from __future__ import annotations

import re

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.filters import IsAdmin
from app.keyboards import admin as akb
from app.services import settings_store
from app.states import AdminFlow
from app.utils import render, texts
from app.utils.render import safe_answer
from app.utils.validators import normalize_phone

router = Router(name="admin_settings")
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())

URL_KEYS = {"reviews_url", "contacts_map_url"}
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,32}$")


async def _show(cb: CallbackQuery, session: AsyncSession, note: str = "") -> None:
    values = await settings_store.get_content(session)
    mode = await settings_store.schedule_mode(session)
    text = texts.admin_settings(mode, values)
    if note:
        text += f"\n\n{note}"
    await render.show_text(cb, session, text, akb.settings_kb(values, mode))


@router.callback_query(F.data == "adm:set")
async def settings_screen(cb: CallbackQuery, session: AsyncSession, state: FSMContext):
    await state.clear()
    await _show(cb, session)
    await safe_answer(cb)


@router.callback_query(F.data.startswith("adm:set_edit:"))
async def settings_edit(cb: CallbackQuery, session: AsyncSession, state: FSMContext):
    key = cb.data.split(":", 2)[2]
    if key not in settings_store.TITLES:
        await safe_answer(cb, "Неизвестное поле", alert=True)
        return
    current = await settings_store.get_value(session, key)
    await state.set_state(AdminFlow.setting_value)
    await state.update_data(
        setting_key=key,
        chat_id=cb.message.chat.id,
        ui_msg_id=cb.message.message_id,
    )

    hint = "Пришли новое значение текстом."
    if key in URL_KEYS:
        hint = "Пришли ссылку (http:// или https://)."
    elif key == "contacts_phone":
        hint = "Пришли номер в формате +7 900 123-45-67."
    elif key == "contacts_username":
        hint = "Пришли username без @ (например, mihalych_auto)."
    elif key == "about_text":
        hint = "Пришли текст. Можно в несколько строк."

    await render.show_text(
        cb,
        session,
        f"<b>✏️ {texts.esc(settings_store.TITLES[key])}</b>\n"
        f"{texts.DIV}\n"
        f"Сейчас: <i>{texts.esc(current) or '—'}</i>\n\n"
        f"{hint}\n"
        "Чтобы очистить поле — отправь точку «.»",
        akb.kb([akb.btn("‹ Настройки", "adm:set")]),
    )
    await safe_answer(cb)


def _validate(key: str, raw: str) -> tuple[str | None, str | None]:
    value = raw.strip()
    if value == ".":
        return "", None
    if key in URL_KEYS:
        if not value.startswith(("http://", "https://")):
            return None, "Ссылка должна начинаться с http:// или https://"
        return value[:500], None
    if key == "contacts_phone":
        phone = normalize_phone(value)
        if phone is None:
            return None, "Не похоже на телефон. Пример: +7 900 123-45-67"
        return phone, None
    if key == "contacts_username":
        value = value.replace("https://t.me/", "").replace("@", "").strip("/")
        if not USERNAME_RE.match(value):
            return None, "Username: 3–32 символа, латиница, цифры и _"
        return value, None
    if key == "about_text":
        return value[:1500], None
    return value[:200], None


@router.message(AdminFlow.setting_value)
async def settings_save(message: Message, session: AsyncSession, state: FSMContext):
    data = await state.get_data()
    key = data.get("setting_key")
    if not key:
        await state.clear()
        await message.answer("Не понял, что менять — открой настройки заново.")
        return

    value, error = _validate(str(key), message.text or "")
    if error:
        await message.answer(error)
        return

    await settings_store.set_value(session, str(key), value or "")
    await state.clear()

    values = await settings_store.get_content(session)
    mode = await settings_store.schedule_mode(session)
    text = texts.admin_settings(mode, values)
    text += f"\n\n✅ {texts.esc(settings_store.TITLES[str(key)])} обновлено."
    await render.render_text(
        message.bot,
        session,
        chat_id=int(data.get("chat_id") or message.chat.id),
        message_id=data.get("ui_msg_id"),
        text=text,
        keyboard=akb.settings_kb(values, mode),
    )


@router.callback_query(F.data == "adm:mode_toggle")
async def mode_toggle(cb: CallbackQuery, session: AsyncSession):
    current = await settings_store.schedule_mode(session)
    new_mode = "slots" if current == "manual" else "manual"
    await settings_store.set_value(session, "schedule_mode", new_mode)
    note = (
        "✅ Включены слоты: клиент видит только свободное время, "
        "двойная запись технически невозможна."
        if new_mode == "slots"
        else "✅ Включены заявки-пожелания: клиент предлагает время, "
        "мастер подтверждает вручную."
    )
    if new_mode == "slots":
        note += (
            f"\n\nРабочие дни и часы берутся из .env: WORKDAYS, WORK_START, WORK_END, "
            "SLOT_STEP_MINUTES."
        )
    await _show(cb, session, note)
    await safe_answer(cb)
