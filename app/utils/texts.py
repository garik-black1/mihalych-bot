from __future__ import annotations

from datetime import date
from html import escape

from app.db.models import Booking, BookingStatus, PortfolioItem, Service
from app.utils.timeutil import fmt_date, fmt_short, fmt_when
from app.utils.validators import format_phone

BRAND = "▎ АВТОСЕРВИС «У МИХАЛЫЧА»"
DIV = "────────────"

STATUS_EMOJI = {
    BookingStatus.PENDING: "⏳",
    BookingStatus.CONFIRMED: "✅",
    BookingStatus.REJECTED: "❌",
    BookingStatus.CANCELLED: "🚫",
    BookingStatus.COMPLETED: "🏁",
}
STATUS_TITLE = {
    BookingStatus.PENDING: "На рассмотрении",
    BookingStatus.CONFIRMED: "Подтверждена",
    BookingStatus.REJECTED: "Отклонена",
    BookingStatus.CANCELLED: "Отменена",
    BookingStatus.COMPLETED: "Выполнена",
}
SOURCE_TITLE = {"new": "новая", "reschedule": "перенос"}


def esc(value: object) -> str:
    return escape(str(value or ""), quote=False)


def home(name: str | None) -> str:
    hello = f"Привет, <b>{esc(name)}</b> 👋" if name else "Привет 👋"
    return (
        f"<b>{BRAND}</b>\n"
        "<i>Ремонт, обслуживание и разговор без лекций</i>\n"
        f"{DIV}\n"
        f"{hello}\n"
        "Расскажи, что тревожит машину, — подскажем, с чего начать, "
        "и подберём удобное время.\n\n"
        "Выбирай раздел 👇"
    )


def services_cover(categories: int, services: int) -> str:
    return (
        "<b>🔧 НАШИ УСЛУГИ</b>\n"
        f"{DIV}\n"
        f"{categories} направлений · {services} услуг\n"
        "Выбери категорию — внутри описание и стоимость.\n\n"
        "<i>Не знаешь, что нужно? Начни с диагностики или задай вопрос мастеру.</i>"
    )


def category_screen(title: str, emoji: str) -> str:
    head = f"{emoji} <b>{esc(title)}</b>" if emoji else f"<b>{esc(title)}</b>"
    return f"{head}\n{DIV}\nВыбери услугу 👇"


def service_card(service: Service, category_title: str) -> str:
    description = esc(service.description) or "Описание уточняется."
    return (
        f"<b>{esc(service.title)}</b>\n"
        f"<i>{esc(category_title)}</i>\n"
        f"{DIV}\n"
        f"{description}\n"
        f"{DIV}\n"
        f"💰 <b>{esc(service.price_text or 'Цена уточняется')}</b>"
    )


def works_caption(item: PortfolioItem, index: int, total: int) -> str:
    return (
        "<b>📸 НАШИ РАБОТЫ</b>\n"
        f"{DIV}\n"
        f"<i>{esc(item.caption) or 'Фото из мастерской'}</i>\n\n"
        f"{index} / {total}"
    )


def reviews(url: str) -> str:
    if url:
        return (
            "<b>⭐ ОТЗЫВЫ КЛИЕНТОВ</b>\n"
            f"{DIV}\n"
            "Живые отзывы — в нашем Telegram-канале.\n"
            "Загляни перед визитом, чтобы понять, как мы работаем."
        )
    return (
        "<b>⭐ ОТЗЫВЫ КЛИЕНТОВ</b>\n"
        f"{DIV}\n"
        "Ссылка на канал с отзывами пока не добавлена.\n"
        "<i>Мастер добавит её в настройках — раздел обновится автоматически.</i>"
    )


def contacts(data: dict[str, str]) -> str:
    address = esc(data.get("contacts_address")) or "уточняется"
    phone_raw = data.get("contacts_phone") or ""
    phone = format_phone(phone_raw) if phone_raw else "уточняется"
    hours = esc(data.get("contacts_hours")) or "уточняется"
    return (
        "<b>📍 КОНТАКТЫ И АДРЕС</b>\n"
        f"{DIV}\n"
        "🏠 <b>Адрес</b>\n"
        f"{address}\n\n"
        "📞 <b>Телефон</b>\n"
        f"{esc(phone)}\n\n"
        "🕒 <b>График</b>\n"
        f"{hours}\n"
        f"{DIV}\n"
        "<i>Перед визитом лучше написать или позвонить — подскажем, когда удобнее.</i>"
    )


def about(text: str) -> str:
    body = esc(text).replace("\n", "\n") if text else "Информация о мастерской скоро появится здесь."
    return f"<b>ℹ️ О МАСТЕРСКОЙ</b>\n{DIV}\n{body}"


def ask_intro() -> str:
    return (
        "<b>💬 ВОПРОС МАСТЕРУ</b>\n"
        f"{DIV}\n"
        "Можно спросить что угодно: стук, запах, лампочка на панели, "
        "«а сколько будет стоить».\n"
        "Опиши ситуацию — мастер ответит в этом чате."
    )


def pick_service() -> str:
    return (
        "<b>📅 ЗАПИСЬ НА ОБСЛУЖИВАНИЕ</b>\n"
        f"{DIV}\n"
        "С чего начнём?\n"
        "Выбери услугу — или попроси консультацию, если не знаешь причину."
    )


def ask_car() -> str:
    return (
        "<b>🚘 Шаг 1 из 6 · Автомобиль</b>\n"
        f"{DIV}\n"
        "Напиши марку и модель.\n"
        "<i>Например: BMW X5, Lada Vesta, Kia Rio</i>"
    )


def ask_year(car: str) -> str:
    return (
        "<b>🗓 Шаг 2 из 6 · Год выпуска</b>\n"
        f"{DIV}\n"
        f"Автомобиль: <b>{esc(car)}</b>\n"
        "Если не помнишь год — просто пропусти этот шаг."
    )


def ask_problem() -> str:
    return (
        "<b>📝 Шаг 3 из 6 · Что беспокоит</b>\n"
        f"{DIV}\n"
        "Опиши проблему своими словами: когда появилась, при каких условиях, "
        "что уже делал.\n\n"
        "<i>Можно пропустить, если пока сложно сформулировать.</i>"
    )


def ask_media(count: int, limit: int) -> str:
    return (
        "<b>📎 Шаг 4 из 6 · Фото и видео</b>\n"
        f"{DIV}\n"
        "Пришли фото или видео неисправности — мастеру будет проще подготовиться.\n\n"
        f"Принято: <b>{count}</b> / {limit}\n\n"
        "<i>Когда закончишь — нажми «Готово».</i>"
    )


def ask_date(slot_mode: bool) -> str:
    hint = (
        "Покажем только дни, где есть свободные места."
        if slot_mode
        else "Выбери день или укажи другую дату — мастер подтвердит время."
    )
    return (
        "<b>📅 Шаг 5 из 6 · Когда удобно</b>\n"
        f"{DIV}\n"
        f"{hint}"
    )


def ask_time(day: date | None, options: list[str], slot_mode: bool) -> str:
    when = fmt_date(day) if day else "ближайшее время"
    if slot_mode:
        subtitle = "Свободное время:"
    else:
        subtitle = "Желаемое время (мастер подтвердит):"
    lines = " · ".join(options[:12]) if options else "нет вариантов"
    return (
        f"<b>🕒 Время на {esc(when)}</b>\n"
        f"{DIV}\n"
        f"{subtitle}\n"
        f"<i>{esc(lines)}</i>"
    )


def ask_name() -> str:
    return (
        "<b>👤 Шаг 6 из 6 · Контакты</b>\n"
        f"{DIV}\n"
        "Как к тебе обращаться?"
    )


def ask_phone() -> str:
    return (
        "<b>📞 Телефон для связи</b>\n"
        f"{DIV}\n"
        "Напиши номер, по которому мастер сможет дозвониться.\n"
        "<i>Например: +7 900 123-45-67</i>"
    )


def booking_summary(
    *,
    name: str,
    phone: str,
    car: str,
    car_year: int | None,
    service_title: str,
    day: date | None,
    at: str | None,
    problem: str,
    media_count: int,
) -> str:
    car_text = esc(car) + (f", {car_year}" if car_year else "")
    problem_text = esc(problem) or "—"
    if len(problem_text) > 240:
        problem_text = problem_text[:240].rstrip() + "…"
    return (
        "<b>✅ ПРОВЕРЬ ЗАЯВКУ</b>\n"
        f"{DIV}\n"
        f"👤 {esc(name)}\n"
        f"📞 {esc(format_phone(phone))}\n"
        f"🚘 {car_text}\n"
        f"🔧 {esc(service_title)}\n"
        f"📅 {esc(fmt_when(day, at))}\n"
        f"📝 {problem_text}\n"
        f"📎 Вложений: {media_count}\n"
        f"{DIV}\n"
        "Всё верно? Отправляем мастеру."
    )


def booking_success(booking: Booking) -> str:
    return (
        "<b>✅ ЗАЯВКА ПРИНЯТА</b>\n"
        f"{DIV}\n"
        f"Номер: <code>{esc(booking.code)}</code>\n"
        f"{esc(booking.service_title)} · {esc(booking.car)}\n"
        f"{esc(fmt_when(booking.preferred_date, booking.preferred_time))}\n"
        f"{DIV}\n"
        "Мастер получит заявку и свяжется с тобой для подтверждения.\n"
        "<i>Мастер уже несётся 🔧</i>"
    )


def my_bookings(items: list[Booking]) -> str:
    if not items:
        return (
            "<b>📋 МОИ ЗАЯВКИ</b>\n"
            f"{DIV}\n"
            "Пока заявок нет.\n"
            "Записаться можно в главном меню — это займёт пару минут."
        )
    lines = []
    for booking in items:
        emoji = STATUS_EMOJI.get(booking.status, "•")
        when = fmt_when(booking.preferred_date, booking.preferred_time)
        lines.append(
            f"{emoji} <b>{esc(booking.code)}</b> · {esc(when)}\n"
            f"   {esc(booking.service_title)} — {esc(booking.status_title)}\n"
        )
    return (
        "<b>📋 МОИ ЗАЯВКИ</b>\n"
        f"{DIV}\n"
        + "\n".join(lines)
        + "\nНажми на заявку, чтобы открыть детали."
    )


def booking_detail(booking: Booking) -> str:
    emoji = STATUS_EMOJI.get(booking.status, "•")
    car = esc(booking.car) + (f", {booking.car_year}" if booking.car_year else "")
    problem = esc(booking.problem) or "—"
    when = fmt_when(booking.preferred_date, booking.preferred_time)
    hint = {
        BookingStatus.PENDING: "Мастер проверит заявку и подтвердит время — уведомление придёт сюда.",
        BookingStatus.CONFIRMED: "Запись подтверждена. Напомним за 24 часа. Если планы поменяются — отмени или перенеси запись ниже.",
        BookingStatus.REJECTED: "Причина: " + (esc(booking.reject_reason) or "не указана") + ".",
        BookingStatus.CANCELLED: "Запись отменена. Если это ошибка — создай новую заявку.",
        BookingStatus.COMPLETED: "Спасибо, что заехал!",
    }.get(booking.status, "")
    return (
        f"<b>ЗАЯВКА <code>{esc(booking.code)}</code></b>\n"
        f"{DIV}\n"
        f"{emoji} <b>{esc(booking.status_title)}</b>\n"
        f"🔧 {esc(booking.service_title)}\n"
        f"🚘 {car}\n"
        f"📅 {esc(when)}\n"
        f"📝 {problem}\n"
        f"📎 Вложений: {len(booking.media)}\n"
        f"{DIV}\n"
        f"<i>{hint}</i>"
    )


def cancel_confirm(booking: Booking) -> str:
    return (
        "<b>Отменить заявку?</b>\n"
        f"{DIV}\n"
        f"<code>{esc(booking.code)}</code> · {esc(fmt_when(booking.preferred_date, booking.preferred_time))}\n"
        "Слот освободится для других клиентов."
    )


def reschedule_intro(booking: Booking) -> str:
    return (
        "<b>🔄 Перенос записи</b>\n"
        f"{DIV}\n"
        f"Заявка <code>{esc(booking.code)}</code>\n"
        "Выбери новый день — мастер подтвердит перенос."
    )


def reminder(booking: Booking) -> str:
    return (
        "<b>🔔 НАПОМИНАНИЕ О ЗАПИСИ</b>\n"
        f"{DIV}\n"
        f"{esc(fmt_when(booking.preferred_date, booking.preferred_time))}\n"
        f"🔧 {esc(booking.service_title)}\n"
        f"🚘 {esc(booking.car)}\n"
        f"{DIV}\n"
        "Ждём тебя. Если планы поменялись — отмени или перенеси запись "
        "в разделе «Мои заявки»."
    )


def question_sent() -> str:
    return (
        "<b>✅ ВОПРОС ОТПРАВЛЕН</b>\n"
        f"{DIV}\n"
        "Мастер получил сообщение и ответит в этом чате или позвонит.\n"
        "<i>Мастер уже несётся 🔧</i>"
    )


def admin_panel(pending: int, confirmed: int, questions: int) -> str:
    return (
        "<b>🛠 АДМИН-ПАНЕЛЬ</b>\n"
        f"{DIV}\n"
        f"⏳ Новых заявок: <b>{pending}</b>\n"
        f"✅ Подтверждено: <b>{confirmed}</b>\n"
        f"❓ Новых вопросов: <b>{questions}</b>\n"
        f"{DIV}\n"
        "Выбери раздел 👇"
    )


def admin_stats(data: dict[str, int]) -> str:
    return (
        "<b>📊 СТАТИСТИКА</b>\n"
        f"{DIV}\n"
        f"Заявок всего: <b>{data['total']}</b>\n"
        f"⏳ В ожидании: {data['pending']}\n"
        f"✅ Подтверждено: {data['confirmed']}\n"
        f"🏁 Выполнено: {data['completed']}\n"
        f"🚫 Отменено: {data['cancelled']}\n"
        f"❌ Отклонено: {data['rejected']}\n"
        f"{DIV}\n"
        f"Клиентов в боте: {data['users']}\n"
        f"Вопросов: {data['questions']} (новых {data['questions_new']})\n"
        f"Фото в галерее: {data['portfolio']}\n"
        f"{DIV}\n"
        f"За последние 7 дней: <b>{data['week']}</b> заявок"
    )


def admin_booking_card(booking: Booking, header: str = "🔔 НОВАЯ ЗАЯВКА") -> str:
    user = booking.user
    username = f"@{esc(user.username)}" if user and user.username else "нет username"
    car = esc(booking.car) + (f", {booking.car_year}" if booking.car_year else "")
    day = fmt_date(booking.preferred_date) if booking.preferred_date else "как можно скорее"
    at = booking.preferred_time or "—"
    problem = esc(booking.problem) or "—"
    return (
        f"<b>{header}</b>\n"
        f"{DIV}\n"
        f"🆔 <code>{esc(booking.code)}</code>\n"
        f"👤 Клиент: <b>{esc(booking.client_name)}</b>\n"
        f"📞 Телефон: {esc(format_phone(booking.client_phone))}\n"
        f"🚘 Автомобиль: {car}\n"
        f"🔧 Услуга: {esc(booking.service_title)}\n"
        f"📅 Желаемая дата: {esc(day)}\n"
        f"🕒 Время: {esc(at)}\n"
        f"📝 Проблема: {problem}\n"
        f"💬 Telegram: {username}\n"
        f"📎 Вложений: {len(booking.media)}\n"
        f"{DIV}\n"
        f"<i>{esc(booking.status_title)} · {esc(SOURCE_TITLE.get(booking.source, booking.source))}</i>"
    )


def admin_question_card(question_id: int, name: str, username: str | None, phone: str | None, text: str, media: int) -> str:
    contact = f"@{esc(username)}" if username else "нет username"
    phone_text = format_phone(phone)
    body = esc(text) or "—"
    return (
        "<b>❓ ВОПРОС ОТ КЛИЕНТА</b>\n"
        f"{DIV}\n"
        f"🆔 <code>Q-{question_id:04d}</code>\n"
        f"👤 {esc(name)} · {contact}\n"
        f"📞 {esc(phone_text)}\n"
        f"📎 Вложений: {media}\n"
        f"{DIV}\n"
        f"{body}"
    )


def admin_services(active: int, hidden: int) -> str:
    return (
        "<b>🧰 УСЛУГИ</b>\n"
        f"{DIV}\n"
        f"Активных: <b>{active}</b> · скрытых: {hidden}\n"
        "Нажми на услугу, чтобы изменить цену или скрыть её от клиентов."
    )


def admin_works(active: int) -> str:
    return (
        "<b>🖼 РАБОТЫ В ГАЛЕРЕЕ</b>\n"
        f"{DIV}\n"
        f"Публикаций: <b>{active}</b>\n"
        "Добавь фото — оно сразу появится у клиентов."
    )


def admin_settings(mode: str, values: dict[str, str]) -> str:
    mode_title = "слоты (только свободное время)" if mode == "slots" else "заявки-пожелания"
    reviews = "задана" if values.get("reviews_url") else "не задана"
    return (
        "<b>⚙️ НАСТРОЙКИ</b>\n"
        f"{DIV}\n"
        f"Режим расписания: <b>{mode_title}</b>\n"
        f"Канал отзывов: {reviews}\n"
        f"Адрес: {esc(values.get('contacts_address')) or '—'}\n"
        f"Телефон: {esc(format_phone(values.get('contacts_phone')))}\n"
        f"График: {esc(values.get('contacts_hours')) or '—'}\n"
        f"Карта: {'задана' if values.get('contacts_map_url') else '—'}\n"
        f"Telegram мастера: {('@' + esc(values.get('contacts_username'))) if values.get('contacts_username') else '—'}\n"
        f"{DIV}\n"
        "Нажми на поле, чтобы изменить."
    )


def admin_list_header(title: str, count: int, page: int, pages: int) -> str:
    return (
        f"<b>{title}</b>\n"
        f"{DIV}\n"
        f"Всего: {count} · страница {page + 1} из {max(pages, 1)}"
    )


def admin_booking_line(booking: Booking) -> str:
    emoji = STATUS_EMOJI.get(booking.status, "•")
    when = fmt_short(booking.preferred_date) if booking.preferred_date else "—"
    at = booking.preferred_time or ""
    return f"{emoji} {esc(booking.code)} · {esc(when)} {esc(at)} · {esc(booking.client_name)}"


def client_confirmed(booking: Booking) -> str:
    return (
        "<b>✅ ЗАПИСЬ ПОДТВЕРЖДЕНА</b>\n"
        f"{DIV}\n"
        f"<code>{esc(booking.code)}</code>\n"
        f"📅 {esc(fmt_when(booking.preferred_date, booking.preferred_time))}\n"
        f"🔧 {esc(booking.service_title)}\n"
        f"🚘 {esc(booking.car)}\n"
        f"{DIV}\n"
        "Ждём тебя. Напомним за 24 часа."
    )


def client_rejected(booking: Booking) -> str:
    reason = esc(booking.reject_reason) or "не указана"
    return (
        "<b>❌ ЗАЯВКА ОТКЛОНЕНА</b>\n"
        f"{DIV}\n"
        f"<code>{esc(booking.code)}</code> · {esc(fmt_when(booking.preferred_date, booking.preferred_time))}\n"
        f"Причина: {reason}\n"
        f"{DIV}\n"
        "Можно выбрать другое время или задать вопрос мастеру."
    )


def client_cancelled(booking: Booking) -> str:
    return (
        "<b>🚫 ЗАПИСЬ ОТМЕНЕНА</b>\n"
        f"{DIV}\n"
        f"<code>{esc(booking.code)}</code> · {esc(fmt_when(booking.preferred_date, booking.preferred_time))}\n"
        "Мастер отменил запись. Свяжись с нами — подберём новое время."
    )


def client_rescheduled(booking: Booking) -> str:
    return (
        "<b>🔄 ЗАЯВКА НА ПЕРЕНОС ОТПРАВЛЕНА</b>\n"
        f"{DIV}\n"
        f"<code>{esc(booking.code)}</code>\n"
        f"Новое время: {esc(fmt_when(booking.preferred_date, booking.preferred_time))}\n"
        f"{DIV}\n"
        "Мастер подтвердит перенос — уведомление придёт сюда."
    )


def admin_client_cancelled(booking: Booking) -> str:
    return (
        "<b>🚫 КЛИЕНТ ОТМЕНИЛ ЗАПИСЬ</b>\n"
        f"{DIV}\n"
        f"<code>{esc(booking.code)}</code> · {esc(fmt_when(booking.preferred_date, booking.preferred_time))}\n"
        f"👤 {esc(booking.client_name)}\n"
        f"📞 {esc(format_phone(booking.client_phone))}\n"
        f"🔧 {esc(booking.service_title)}\n"
        "Слот освобождён."
    )


def no_access() -> str:
    return "⛔ Эта функция доступна только администратору мастерской."


def error_text() -> str:
    return (
        "😔 Что-то пошло не так.\n"
        "Попробуй ещё раз или вернись в главное меню — заявка не потеряется."
    )
