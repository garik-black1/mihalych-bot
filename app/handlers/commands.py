from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import User
from app.keyboards import client as kb
from app.utils import render, texts

router = Router(name="commands")


@router.message(CommandStart())
async def start(message: Message, session: AsyncSession, state: FSMContext, db_user: User):
    await state.clear()
    await render.show_photo(
        message, session, "garage", texts.home(db_user.first_name), kb.main_menu()
    )


@router.message(Command("help"))
async def help_command(message: Message):
    await message.answer(
        "<b>Как пользоваться ботом</b>\n"
        f"{texts.DIV}\n"
        "🔧 «Наши услуги» — что делаем и сколько стоит.\n"
        "📅 «Записаться» — заявка на ремонт за пару минут.\n"
        "📋 «Мои заявки» — статус, отмена и перенос.\n"
        "💬 «Задать вопрос» — написать мастеру напрямую.\n\n"
        "/cancel — прервать заполнение формы.",
        reply_markup=kb.kb([kb.btn("⌂ В меню", "home")]),
    )


@router.message(Command("cancel"))
async def cancel_command(
    message: Message, state: FSMContext, db_user: User, session: AsyncSession
):
    await state.clear()
    await message.answer("Ок, всё отменил. Если понадобится — начнём заново.")
    await render.show_photo(
        message, session, "garage", texts.home(db_user.first_name), kb.main_menu()
    )
