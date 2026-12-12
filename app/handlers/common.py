from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from app.utils import texts
from app.utils.render import safe_answer

router = Router(name="common")


@router.message(Command("admin"))
async def admin_denied(message: Message):
    await message.answer(texts.no_access())


@router.callback_query(F.data.startswith("adm:"))
async def admin_callback_denied(cb: CallbackQuery):
    from app.config import settings

    if cb.from_user and cb.from_user.id in settings.admins:
        await safe_answer(cb, "Кнопка устарела. Открой /admin заново.", alert=True)
        return
    await safe_answer(cb, texts.no_access(), alert=True)
