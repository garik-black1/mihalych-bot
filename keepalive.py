"""Точка входа для Render (Web Service).

Отдаёт 200 OK на "/" и "/health" на порту из переменной PORT и параллельно
запускает обычный polling-бот из app.main. Любые изменения в логике бота не
нужны — здесь только HTTP-обёртка, которая нужна бесплатному веб-сервису Render
(он требует открытый порт и не даёт бесплатных background worker'ов).

Локально бот по-прежнему запускается через `python run.py` (без веб-сервера).
"""

from __future__ import annotations

import asyncio
import logging
import os
import signal
from contextlib import suppress

from aiohttp import web

from app.config import settings
from app.main import main as bot_main
from app.utils.logging import setup_logging

log = logging.getLogger("keepalive")

PORT = int(os.environ.get("PORT", "8080"))
HOST = os.environ.get("HOST", "0.0.0.0")


async def health(request: web.Request) -> web.Response:
    # Бэкенд в ответе — чтобы после переезда на Postgres это было видно снаружи.
    return web.Response(text=f"ok {settings.db_backend}", content_type="text/plain")


def make_app() -> web.Application:
    app = web.Application()
    app.router.add_get("/", health)
    app.router.add_get("/health", health)
    app.router.add_get("/healthz", health)
    return app


async def _wait_for_stop() -> None:
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        # На Windows add_signal_handler не поддерживается — там хватает KeyboardInterrupt.
        with suppress(NotImplementedError, RuntimeError, ValueError):
            loop.add_signal_handler(sig, stop.set)
    await stop.wait()


async def amain() -> None:
    setup_logging(settings.log_level)

    runner = web.AppRunner(make_app(), access_log=None)
    await runner.setup()
    site = web.TCPSite(runner, HOST, PORT)
    await site.start()
    log.info("Keepalive слушает http://%s:%s", HOST, PORT)

    bot_task = asyncio.create_task(bot_main(), name="bot")
    stop_task = asyncio.create_task(_wait_for_stop(), name="stop-signal")

    done, _pending = await asyncio.wait(
        {bot_task, stop_task}, return_when=asyncio.FIRST_COMPLETED
    )

    if bot_task in done:
        # Бот упал сам (неверный токен, нет сети) — гасим сервис, Render перезапустит.
        stop_task.cancel()
        with suppress(asyncio.CancelledError):
            await stop_task
        await runner.cleanup()
        error = bot_task.exception()
        if error is not None:
            log.error("Поллинг остановился с ошибкой", exc_info=error)
            raise error
        return

    # Пришёл SIGTERM/SIGINT от хостинга — мягко останавливаем бота.
    log.info("Получен сигнал остановки, завершаю работу")
    bot_task.cancel()
    with suppress(asyncio.CancelledError):
        await bot_task
    await runner.cleanup()


if __name__ == "__main__":
    try:
        asyncio.run(amain())
    except KeyboardInterrupt:
        print("\nОстановлено вручную.")
