from __future__ import annotations

import asyncio
import logging
import time
from contextlib import suppress

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand, BotCommandScopeChat, ErrorEvent

from app.config import settings
from app.db.base import SessionLocal, init_db
from app.handlers import admin as admin_handlers
from app.handlers import booking as booking_handlers
from app.handlers import commands, common, fallback, menu, my, questions
from app.middlewares import DbSessionMiddleware, ThrottleMiddleware, UserMiddleware
from app.services import notify
from app.services.scheduler import reminder_worker
from app.services.seed import seed_all
from app.utils import texts
from app.utils.logging import setup_logging

log = logging.getLogger(__name__)

_error_notified_at = 0.0


async def handle_error(event: ErrorEvent) -> None:
    global _error_notified_at
    exc = event.exception
    log.error(
        "Ошибка при обработке update",
        exc_info=(type(exc), exc, exc.__traceback__),
    )

    now = time.monotonic()
    if now - _error_notified_at > 60:
        _error_notified_at = now
        try:
            await notify.notify_admins(
                event.bot,
                "⚠️ <b>Ошибка в боте</b>\n"
                f"{texts.DIV}\n"
                f"<code>{texts.esc(repr(exc))[:700]}</code>\n"
                "Подробности — в data/bot.log",
            )
        except Exception:
            log.debug("Не удалось сообщить об ошибке админам", exc_info=True)

    update = event.update
    try:
        if update.callback_query is not None:
            await update.callback_query.answer(
                "Что-то пошло не так. Попробуй ещё раз.", show_alert=True
            )
        elif update.message is not None:
            await update.message.answer(texts.error_text())
    except Exception:
        pass


async def _set_commands(bot: Bot) -> None:
    base = [
        BotCommand(command="start", description="Главное меню"),
        BotCommand(command="help", description="Как пользоваться ботом"),
        BotCommand(command="cancel", description="Отменить заполнение формы"),
    ]
    await bot.set_my_commands(base)
    for admin_id in settings.admins:
        try:
            await bot.set_my_commands(
                base + [BotCommand(command="admin", description="Админ-панель")],
                scope=BotCommandScopeChat(chat_id=admin_id),
            )
        except Exception:
            log.warning("Не удалось выставить команды для админа %s", admin_id)


def create_dispatcher() -> Dispatcher:
    dp = Dispatcher(storage=MemoryStorage())
    dp.update.outer_middleware(DbSessionMiddleware())
    dp.update.outer_middleware(UserMiddleware())
    dp.update.middleware(ThrottleMiddleware())
    dp.include_routers(
        commands.router,
        admin_handlers.router,
        common.router,
        menu.router,
        questions.router,
        booking_handlers.router,
        my.router,
        fallback.router,
    )
    dp.errors.register(handle_error)
    return dp


async def main() -> None:
    setup_logging(settings.log_level)

    if not settings.bot_token:
        log.error(
            "BOT_TOKEN не задан. Скопируйте .env.example в .env и укажите токен от @BotFather."
        )
        raise SystemExit(1)

    if not settings.admins:
        log.warning("ADMIN_IDS пуст: заявки будут создаваться, но уведомления некому отправлять.")

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = create_dispatcher()

    await init_db()
    async with SessionLocal() as session:
        await seed_all(session)
        await session.commit()

    await _set_commands(bot)

    reminder_task = asyncio.create_task(reminder_worker(bot), name="reminders")
    log.info("Бот запущен. Режим расписания: %s", settings.schedule_mode)
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        reminder_task.cancel()
        with suppress(asyncio.CancelledError):
            await reminder_task
        await bot.session.close()
        log.info("Бот остановлен")
