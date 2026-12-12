import asyncio

from aiogram.exceptions import TelegramNetworkError, TelegramUnauthorizedError

from app.main import main

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nОстановлено вручную.")
    except TelegramUnauthorizedError:
        print(
            "\nTelegram отклонил токен.\n"
            "Проверьте BOT_TOKEN в .env: возможно, он скопирован не полностью "
            "или отозван в @BotFather.\n"
        )
    except TelegramNetworkError as exc:
        print(f"\nНет связи с Telegram. Проверьте интернет/прокси.\n{exc}\n")
