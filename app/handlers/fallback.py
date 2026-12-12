from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.keyboards import client as kb
from app.utils.render import safe_answer

router = Router(name="fallback")


@router.message()
async def any_message(message: Message, state: FSMContext):
    current = await state.get_state()
    if current:
        await message.answer(
            "Сейчас бот ждёт ответ на шаг формы. "
            "Пришли данные текстом или нажми «Отмена» в карточке выше."
        )
        return
    await message.answer(
        "Не понял сообщение. Вот меню — выбери нужный раздел 👇",
        reply_markup=kb.main_menu(),
    )


@router.callback_query(F.data)
async def any_callback(cb: CallbackQuery):
    await safe_answer(cb, "Кнопка устарела. Открой меню заново.", alert=True)
