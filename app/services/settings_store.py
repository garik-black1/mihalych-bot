from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.models import Setting

# Значения по умолчанию берутся из .env и далее живут в БД.
DEFAULTS: dict[str, str] = {
    "reviews_url": settings.reviews_url,
    "contacts_address": settings.contacts_address,
    "contacts_phone": settings.contacts_phone,
    "contacts_hours": settings.contacts_hours,
    "contacts_map_url": settings.contacts_map_url,
    "contacts_username": settings.contacts_username,
    "about_text": settings.about_text,
    "schedule_mode": settings.schedule_mode,
}

TITLES: dict[str, str] = {
    "reviews_url": "Ссылка на канал отзывов",
    "contacts_address": "Адрес",
    "contacts_phone": "Телефон",
    "contacts_hours": "График работы",
    "contacts_map_url": "Ссылка на карту",
    "contacts_username": "Telegram мастера (без @)",
    "about_text": "Текст «О мастерской»",
    "schedule_mode": "Режим расписания",
}


async def seed_defaults(session: AsyncSession) -> None:
    for key, value in DEFAULTS.items():
        if await session.get(Setting, key) is None:
            session.add(Setting(key=key, value=value))
    await session.flush()


async def get_value(session: AsyncSession, key: str, default: str = "") -> str:
    row = await session.get(Setting, key)
    if row is None:
        return default
    return row.value


async def get_content(session: AsyncSession) -> dict[str, str]:
    result = dict(DEFAULTS)
    for key in DEFAULTS:
        result[key] = await get_value(session, key, DEFAULTS[key])
    return result


async def set_value(session: AsyncSession, key: str, value: str) -> None:
    row = await session.get(Setting, key)
    if row is None:
        session.add(Setting(key=key, value=value))
    else:
        row.value = value
    await session.flush()


async def schedule_mode(session: AsyncSession) -> str:
    mode = (await get_value(session, "schedule_mode", settings.schedule_mode)).strip().lower()
    return mode if mode in {"manual", "slots"} else "manual"
