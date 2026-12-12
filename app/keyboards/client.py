from __future__ import annotations

from datetime import date

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.db.models import Booking, BookingStatus, PortfolioItem, Service, ServiceCategory
from app.utils.timeutil import fmt_short


def btn(text: str, data: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, callback_data=data)


def url_btn(text: str, url: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, url=url)


def kb(*rows: list[InlineKeyboardButton]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[row for row in rows if row])


def nav_row(back: str | None = "home") -> list[InlineKeyboardButton]:
    row = []
    if back:
        row.append(btn("‹ Назад", back))
    row.append(btn("⌂ Меню", "home"))
    return row


def main_menu() -> InlineKeyboardMarkup:
    return kb(
        [btn("🔧 Наши услуги", "services"), btn("📅 Записаться", "bk:start")],
        [btn("📸 Наши работы", "works:0"), btn("⭐ Отзывы", "reviews")],
        [btn("📍 Контакты", "contacts"), btn("ℹ️ О мастерской", "about")],
        [btn("💬 Задать вопрос", "ask")],
        [btn("📋 Мои заявки", "my")],
    )


def services_kb(categories: list[ServiceCategory]) -> InlineKeyboardMarkup:
    rows = []
    for category in categories:
        label = f"{category.emoji} {category.title}".strip()
        rows.append([btn(label, f"svc:cat:{category.id}")])
    rows.append(nav_row())
    rows.append([btn("📅 Записаться", "bk:start")])
    return kb(*rows)


def category_kb(services: list[Service], category_id: int) -> InlineKeyboardMarkup:
    rows = []
    for service in services:
        price = service.price_text or "Цена уточняется"
        rows.append([btn(f"{service.title} · {price}", f"svc:{service.id}")])
    rows.append(nav_row("services"))
    return kb(*rows)


def service_kb(service: Service) -> InlineKeyboardMarkup:
    return kb(
        [btn("📅 Записаться", f"bk:svc:{service.id}")],
        nav_row(f"svc:cat:{service.category_id}"),
    )


def booking_services_kb(services: list[Service]) -> InlineKeyboardMarkup:
    rows = [[btn("🎤 Не знаю, нужна консультация", "bk:consult")]]
    for service in services:
        rows.append([btn(f"🔧 {service.title}", f"bk:svc:{service.id}")])
    rows.append(nav_row())
    return kb(*rows)


def back_only(back: str) -> InlineKeyboardMarkup:
    return kb(nav_row(back))


def skip_kb(back: str, skip_data: str) -> InlineKeyboardMarkup:
    return kb([btn("⏭ Пропустить", skip_data)], nav_row(back))


def media_kb() -> InlineKeyboardMarkup:
    return kb(
        [btn("✅ Готово", "bk:media_done")],
        [btn("⏭ Без файлов", "bk:media_skip")],
        nav_row("bk:back_problem"),
    )


def date_kb(days: list[date], *, slot_mode: bool) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    current: list[InlineKeyboardButton] = []
    for day in days:
        current.append(btn(fmt_short(day), f"bk:d:{day.isoformat()}"))
        if len(current) == 3:
            rows.append(current)
            current = []
    if current:
        rows.append(current)
    if not slot_mode:
        rows.append([btn("🚀 Как можно скорее", "bk:d:asap")])
        rows.append([btn("⌨️ Другая дата", "bk:d:other")])
    rows.append(nav_row("bk:back_problem"))
    return kb(*rows)


def time_kb(options: list[str], *, slot_mode: bool) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    current: list[InlineKeyboardButton] = []
    for option in options:
        current.append(btn(option, f"bk:t:{option}"))
        if len(current) == 3:
            rows.append(current)
            current = []
    if current:
        rows.append(current)
    if not slot_mode:
        rows.append([btn("⌨️ Другое время", "bk:t:other")])
    rows.append(nav_row("bk:back_date"))
    return kb(*rows)


def name_kb(suggested: str | None) -> InlineKeyboardMarkup:
    rows = []
    if suggested:
        rows.append([btn(f"👤 Я — {suggested}", "bk:name_tg")])
    rows.append(nav_row("bk:back_date"))
    return kb(*rows)


def phone_kb() -> InlineKeyboardMarkup:
    return kb(nav_row("bk:back_name"))


def confirm_kb() -> InlineKeyboardMarkup:
    return kb(
        [btn("✅ Отправить заявку", "bk:submit")],
        [btn("✏️ Изменить данные", "bk:back_car")],
        [btn("✖️ Отменить", "bk:cancel")],
    )


def success_kb() -> InlineKeyboardMarkup:
    return kb([btn("📋 Мои заявки", "my")], [btn("⌂ В меню", "home")])


def works_kb(index: int, total: int) -> InlineKeyboardMarkup:
    nav: list[InlineKeyboardButton] = []
    if index > 0:
        nav.append(btn("◀", f"works:{index - 1}"))
    nav.append(btn(f"{index + 1}/{total}", "noop"))
    if index < total - 1:
        nav.append(btn("▶", f"works:{index + 1}"))
    return kb(nav, nav_row())


def contacts_kb(map_url: str, username: str, phone: str) -> InlineKeyboardMarkup:
    rows = []
    if map_url.startswith(("http://", "https://")):
        rows.append([url_btn("🗺 Открыть на карте", map_url)])
    if username:
        rows.append([url_btn("💬 Написать мастеру", f"https://t.me/{username.lstrip('@')}")])
    if phone:
        rows.append([btn("📞 Показать телефон", "contacts:phone")])
    rows.append(nav_row())
    return kb(*rows)


def reviews_kb(url: str) -> InlineKeyboardMarkup:
    rows = []
    if url.startswith(("http://", "https://")):
        rows.append([url_btn("⭐ Открыть канал отзывов", url)])
    rows.append(nav_row())
    return kb(*rows)


def about_kb() -> InlineKeyboardMarkup:
    return kb([btn("📅 Записаться", "bk:start")], nav_row())


def my_bookings_kb(items: list[Booking]) -> InlineKeyboardMarkup:
    rows = []
    for booking in items[:8]:
        rows.append([btn(f"{booking.code} · {booking.service_title}", f"my:{booking.id}")])
    rows.append(nav_row())
    return kb(*rows)


def booking_actions_kb(booking: Booking, *, reschedule: bool = True) -> InlineKeyboardMarkup:
    rows = []
    if booking.status in {BookingStatus.PENDING, BookingStatus.CONFIRMED}:
        if reschedule:
            rows.append([btn("🔄 Перенести", f"my:move:{booking.id}")])
        rows.append([btn("✖️ Отменить запись", f"my:cancel:{booking.id}")])
    rows.append(nav_row("my"))
    return kb(*rows)


def cancel_confirm_kb(booking_id: int) -> InlineKeyboardMarkup:
    return kb(
        [btn("Да, отменить", f"my:cancel_yes:{booking_id}")],
        [btn("Нет, оставить", f"my:{booking_id}")],
    )


def question_kb() -> InlineKeyboardMarkup:
    return kb(
        [btn("✅ Отправить мастеру", "ask:send")],
        [btn("✖️ Отмена", "ask:cancel")],
    )


def reschedule_date_kb(days: list[date], *, slot_mode: bool) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    current: list[InlineKeyboardButton] = []
    for day in days:
        current.append(btn(fmt_short(day), f"mv:d:{day.isoformat()}"))
        if len(current) == 3:
            rows.append(current)
            current = []
    if current:
        rows.append(current)
    if not slot_mode:
        rows.append([btn("⌨️ Другая дата", "mv:d:other")])
    rows.append([btn("‹ К заявке", "my")])
    return kb(*rows)


def reschedule_time_kb(options: list[str], *, slot_mode: bool, booking_id: int) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    current: list[InlineKeyboardButton] = []
    for option in options:
        current.append(btn(option, f"mv:t:{option}"))
        if len(current) == 3:
            rows.append(current)
            current = []
    if current:
        rows.append(current)
    if not slot_mode:
        rows.append([btn("⌨️ Другое время", "mv:t:other")])
    rows.append([btn("‹ К заявке", f"my:{booking_id}")])
    return kb(*rows)
