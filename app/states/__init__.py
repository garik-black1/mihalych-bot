from __future__ import annotations

from aiogram.fsm.state import State, StatesGroup


class BookingFlow(StatesGroup):
    car = State()
    year = State()
    problem = State()
    media = State()
    date = State()
    date_custom = State()
    time = State()
    time_custom = State()
    name = State()
    phone = State()
    confirm = State()


class RescheduleFlow(StatesGroup):
    date = State()
    date_custom = State()
    time = State()
    time_custom = State()


class QuestionFlow(StatesGroup):
    text = State()
    media = State()


class AdminFlow(StatesGroup):
    reject_reason = State()
    service_title = State()
    service_description = State()
    service_price = State()
    price_edit = State()
    portfolio_photo = State()
    portfolio_caption = State()
    setting_value = State()
