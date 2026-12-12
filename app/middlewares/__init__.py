from __future__ import annotations

import time
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, Update
from sqlalchemy import select

from app.config import settings
from app.db.base import SessionLocal
from app.db.models import User
from app.utils.render import safe_answer

Handler = Callable[[Any, dict[str, Any]], Awaitable[Any]]


class DbSessionMiddleware(BaseMiddleware):
    async def __call__(self, handler: Handler, event: Update, data: dict[str, Any]):
        async with SessionLocal() as session:
            data["session"] = session
            try:
                result = await handler(event, data)
                await session.commit()
                return result
            except Exception:
                await session.rollback()
                raise


class UserMiddleware(BaseMiddleware):
    async def __call__(self, handler: Handler, event: Update, data: dict[str, Any]):
        session = data.get("session")
        tg_user = data.get("event_from_user")
        if session is not None and tg_user is not None and not tg_user.is_bot:
            db_user = await session.scalar(select(User).where(User.tg_id == tg_user.id))
            if db_user is None:
                db_user = User(
                    tg_id=tg_user.id,
                    username=tg_user.username,
                    first_name=tg_user.first_name,
                )
                session.add(db_user)
                await session.flush()
            else:
                if db_user.username != tg_user.username:
                    db_user.username = tg_user.username
                if db_user.first_name != tg_user.first_name:
                    db_user.first_name = tg_user.first_name
            data["db_user"] = db_user
        return await handler(event, data)


class ThrottleMiddleware(BaseMiddleware):
    """Мягкий антифлуд: не даёт спамить кнопками, не мешает альбомам."""

    def __init__(self) -> None:
        self._last: dict[int, float] = {}

    async def __call__(self, handler: Handler, event: Update, data: dict[str, Any]):
        tg_user = data.get("event_from_user")
        if tg_user is None or not settings.throttle_seconds:
            return await handler(event, data)

        message: Message | None = getattr(event, "message", None)
        if message is not None and message.media_group_id:
            return await handler(event, data)

        now = time.monotonic()
        last = self._last.get(tg_user.id, 0.0)
        if now - last < settings.throttle_seconds:
            callback: CallbackQuery | None = getattr(event, "callback_query", None)
            if callback is not None:
                await safe_answer(callback, "Секунду 🙂")
            return None
        self._last[tg_user.id] = now
        return await handler(event, data)
