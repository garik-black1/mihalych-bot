from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.config import settings

MONTHS = (
    "января",
    "февраля",
    "марта",
    "апреля",
    "мая",
    "июня",
    "июля",
    "августа",
    "сентября",
    "октября",
    "ноября",
    "декабря",
)
WEEKDAYS = ("пн", "вт", "ср", "чт", "пт", "сб", "вс")


def local_tz() -> ZoneInfo:
    return ZoneInfo(settings.timezone)


def now_local() -> datetime:
    return datetime.now(local_tz())


def today_local() -> date:
    return now_local().date()


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def parse_hhmm(value: str) -> time | None:
    try:
        hours, minutes = value.strip().split(":")
        result = time(int(hours), int(minutes))
    except (ValueError, AttributeError):
        return None
    if not (0 <= result.hour <= 23 and 0 <= result.minute <= 59):
        return None
    return result


def fmt_date(day: date, with_year: bool | None = None) -> str:
    if with_year is None:
        with_year = day.year != today_local().year
    text = f"{day.day} {MONTHS[day.month - 1]}"
    return f"{text} {day.year}" if with_year else text


def fmt_short(day: date) -> str:
    return f"{WEEKDAYS[day.weekday()]}, {day.day:02d}.{day.month:02d}"


def fmt_date_iso(day: date) -> str:
    return day.isoformat()


def fmt_when(day: date | None, at: str | None) -> str:
    if day is None:
        return "как можно скорее"
    result = fmt_date(day)
    if at:
        result += f", {at}"
    return result


def parse_date_input(raw: str) -> date | None:
    """Понимает 28.11, 28.11.2026, 28/11/2026, 2026-11-28."""
    text = (raw or "").strip().replace("/", ".").replace("-", ".")
    parts = [p for p in text.split(".") if p]
    try:
        if len(parts) == 2:
            day, month = int(parts[0]), int(parts[1])
            year = today_local().year
        elif len(parts) == 3:
            if len(parts[0]) == 4:
                year, month, day = int(parts[0]), int(parts[1]), int(parts[2])
            else:
                day, month, year = int(parts[0]), int(parts[1]), int(parts[2])
        else:
            return None
        parsed = date(year, month, day)
    except ValueError:
        return None
    if parsed < today_local() or parsed > today_local() + timedelta(days=settings.max_days_ahead):
        return None
    return parsed


def slot_datetime(day: date, at: str | None) -> datetime | None:
    parsed = parse_hhmm(at or "")
    if parsed is None:
        return None
    return datetime.combine(day, parsed, tzinfo=local_tz())


def upcoming_days(count: int, *, start_offset: int = 1) -> list[date]:
    start = today_local() + timedelta(days=start_offset)
    return [start + timedelta(days=i) for i in range(count)]


def work_time_options() -> list[str]:
    start = parse_hhmm(settings.work_start) or time(9, 0)
    end = parse_hhmm(settings.work_end) or time(19, 0)
    step = max(15, settings.slot_step_minutes)
    result: list[str] = []
    cursor = datetime.combine(date(2000, 1, 1), start)
    finish = datetime.combine(date(2000, 1, 1), end)
    while cursor < finish:
        result.append(cursor.strftime("%H:%M"))
        cursor += timedelta(minutes=step)
    return result


def human_timedelta(target: datetime) -> str:
    delta = target - now_local()
    if delta.total_seconds() < 0:
        return "уже прошло"
    hours = int(delta.total_seconds() // 3600)
    if hours < 1:
        return "меньше часа"
    if hours < 24:
        return f"{hours} ч"
    return f"{hours // 24} дн."
