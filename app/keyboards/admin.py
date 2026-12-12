from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.db.models import Booking, PortfolioItem, Service
from app.keyboards.client import btn, kb


def panel_kb(pending: int, questions: int) -> InlineKeyboardMarkup:
    pending_label = f"⏳ Новые заявки ({pending})" if pending else "⏳ Новые заявки"
    questions_label = f"❓ Вопросы ({questions})" if questions else "❓ Вопросы"
    return kb(
        [btn(pending_label, "adm:new"), btn("📋 Все записи", "adm:all:0")],
        [btn("🧰 Услуги", "adm:svc"), btn("🖼 Работы", "adm:works")],
        [btn("⚙️ Настройки", "adm:set"), btn("📊 Статистика", "adm:stats")],
        [btn(questions_label, "adm:questions")],
        [btn("🧭 В бот", "home")],
    )


def booking_admin_kb(booking: Booking) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    if booking.status == "pending":
        rows.append([btn("✅ Подтвердить", f"adm:ok:{booking.id}")])
        rows.append([btn("❌ Отклонить", f"adm:no:{booking.id}")])
    if booking.status == "confirmed":
        rows.append([btn("🏁 Выполнена", f"adm:done:{booking.id}")])
        rows.append([btn("✖️ Отменить", f"adm:cancel:{booking.id}")])
    rows.append([btn("💬 Связаться с клиентом", f"adm:contact:{booking.id}")])
    rows.append([btn("📋 Все записи", "adm:all:0")])
    return kb(*rows)


def reject_kb(booking_id: int) -> InlineKeyboardMarkup:
    return kb(
        [btn("Без причины", f"adm:no_skip:{booking_id}")],
        [btn("‹ Отмена", f"adm:booking:{booking_id}")],
    )


def list_nav(prefix: str, page: int, pages: int) -> list[InlineKeyboardButton]:
    row: list[InlineKeyboardButton] = []
    if page > 0:
        row.append(btn("◀", f"{prefix}:{page - 1}"))
    row.append(btn(f"{page + 1}/{max(pages, 1)}", "noop"))
    if page + 1 < pages:
        row.append(btn("▶", f"{prefix}:{page + 1}"))
    return row


def all_bookings_kb(items: list[Booking], page: int, pages: int) -> InlineKeyboardMarkup:
    rows = [
        [btn(f"{booking.code} · {booking.status_title}", f"adm:booking:{booking.id}")]
        for booking in items
    ]
    rows.append(list_nav("adm:all", page, pages))
    rows.append([btn("‹ Панель", "adm:panel")])
    return kb(*rows)


def pending_kb(items: list[Booking]) -> InlineKeyboardMarkup:
    rows = [
        [btn(f"{booking.code} · {booking.client_name}", f"adm:booking:{booking.id}")]
        for booking in items[:10]
    ]
    rows.append([btn("📋 Все записи", "adm:all:0")])
    rows.append([btn("‹ Панель", "adm:panel")])
    return kb(*rows)


def questions_kb(items) -> InlineKeyboardMarkup:
    rows = []
    for question in items[:10]:
        status = "🆕" if question.status == "new" else "✅"
        rows.append([btn(f"{status} Q-{question.id:04d}", f"adm:q:{question.id}")])
    rows.append([btn("‹ Панель", "adm:panel")])
    return kb(*rows)


def question_admin_kb(question_id: int) -> InlineKeyboardMarkup:
    return kb(
        [btn("✅ Обработано", f"adm:qdone:{question_id}")],
        [btn("‹ Панель", "adm:panel")],
    )


def services_admin_kb(services: list[Service]) -> InlineKeyboardMarkup:
    rows = []
    for service in services:
        mark = "✅" if service.is_active else "🚫"
        rows.append(
            [
                btn(f"{mark} {service.title}", f"adm:svc_toggle:{service.id}"),
                btn("💰", f"adm:svc_price:{service.id}"),
            ]
        )
    rows.append([btn("➕ Добавить услугу", "adm:svc_add")])
    rows.append([btn("‹ Панель", "adm:panel")])
    return kb(*rows)


def service_categories_kb(categories) -> InlineKeyboardMarkup:
    rows = [[btn(category.title, f"adm:svc_newcat:{category.id}")] for category in categories]
    rows.append([btn("‹ Отмена", "adm:svc")])
    return kb(*rows)


def works_admin_kb(items: list[PortfolioItem]) -> InlineKeyboardMarkup:
    rows = []
    for item in items:
        caption = (item.caption or "без подписи")[:28]
        mark = "✅" if item.is_active else "🚫"
        rows.append(
            [
                btn(f"{mark} {caption}", f"adm:work_toggle:{item.id}"),
                btn("🗑", f"adm:work_del:{item.id}"),
            ]
        )
    rows.append([btn("➕ Добавить фото", "adm:work_add")])
    rows.append([btn("‹ Панель", "adm:panel")])
    return kb(*rows)


def settings_kb(values: dict[str, str], mode: str) -> InlineKeyboardMarkup:
    mode_label = "🕓 Режим: слоты" if mode == "slots" else "🕓 Режим: пожелания"
    return kb(
        [btn("🏠 Адрес", "adm:set_edit:contacts_address"), btn("📞 Телефон", "adm:set_edit:contacts_phone")],
        [btn("🕒 График", "adm:set_edit:contacts_hours")],
        [btn("🗺 Ссылка на карту", "adm:set_edit:contacts_map_url")],
        [btn("💬 Telegram мастера", "adm:set_edit:contacts_username")],
        [btn("⭐ Канал отзывов", "adm:set_edit:reviews_url")],
        [btn("ℹ️ О мастерской", "adm:set_edit:about_text")],
        [btn(mode_label, "adm:mode_toggle")],
        [btn("‹ Панель", "adm:panel")],
    )
