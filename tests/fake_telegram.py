from __future__ import annotations

from datetime import datetime

from aiogram import Bot
from aiogram.types import (
    CallbackQuery,
    Chat,
    Message,
    PhotoSize,
    Update,
    User,
)


class FakeBot(Bot):
    """Бот без сети: записывает вызовы и отдаёт правдоподобные сообщения."""

    def __init__(self) -> None:
        super().__init__(token="123456:TEST_TOKEN_FOR_LOCAL_TESTS")
        self.calls: list[tuple[str, dict]] = []
        self._mid = 100

    def _photo(self) -> PhotoSize:
        return PhotoSize.model_construct(
            file_id="test-file-id", file_unique_id="uniq", width=100, height=100
        )

    def _message(self, chat_id: int, message_id: int | None = None, **kwargs) -> Message:
        if message_id is None:
            self._mid += 1
            message_id = self._mid
        return Message.model_construct(
            message_id=message_id,
            date=datetime.now(),
            chat=Chat.model_construct(id=chat_id, type="private"),
            **kwargs,
        )

    async def send_message(self, chat_id, text, **kwargs):
        self.calls.append(("send_message", {"chat_id": chat_id, "text": text, **kwargs}))
        return self._message(chat_id, text=text)

    async def send_photo(self, chat_id, photo, caption=None, **kwargs):
        self.calls.append(
            ("send_photo", {"chat_id": chat_id, "caption": caption, "photo": str(photo)})
        )
        return self._message(chat_id, photo=[self._photo()], caption=caption)

    async def edit_message_text(self, chat_id, message_id, text, **kwargs):
        self.calls.append(
            ("edit_message_text", {"chat_id": chat_id, "message_id": message_id, "text": text})
        )
        return self._message(chat_id, message_id=message_id, text=text)

    async def edit_message_media(self, chat_id, message_id, media, **kwargs):
        caption = getattr(media, "caption", None)
        self.calls.append(
            (
                "edit_message_media",
                {"chat_id": chat_id, "message_id": message_id, "caption": caption},
            )
        )
        return self._message(chat_id, message_id=message_id, photo=[self._photo()], caption=caption)

    async def edit_message_caption(self, chat_id, message_id, caption=None, **kwargs):
        self.calls.append(
            ("edit_message_caption", {"chat_id": chat_id, "message_id": message_id, "caption": caption})
        )
        return self._message(chat_id, message_id=message_id, caption=caption)

    async def delete_message(self, chat_id, message_id, **kwargs):
        self.calls.append(("delete_message", {"chat_id": chat_id, "message_id": message_id}))
        return True

    async def answer_callback_query(self, callback_query_id, **kwargs):
        self.calls.append(("answer_callback_query", dict(kwargs)))
        return True

    async def __call__(self, method, request_timeout=None):
        # Перехватывает shortcut-вызовы вроде CallbackQuery.answer()
        self.calls.append((type(method).__name__, method.model_dump(exclude_none=True)))
        return True

    async def set_my_commands(self, *args, **kwargs):
        return True

    # ── помощники для проверок ───────────────────────────────────

    def texts(self) -> list[str]:
        result = []
        for name, payload in self.calls:
            value = payload.get("text") or payload.get("caption")
            if value:
                result.append(value)
        return result

    def last_text(self) -> str:
        values = self.texts()
        assert values, "бот не отправил ни одного текста"
        return values[-1]

    def has(self, needle: str) -> bool:
        return any(needle in value for value in self.texts())


class Harness:
    def __init__(self, bot: FakeBot, dp, user_id: int = 42, chat_id: int = 42) -> None:
        self.bot = bot
        self.dp = dp
        self.user = User.model_construct(
            id=user_id, is_bot=False, first_name="Иван", username="ivan"
        )
        self.chat = Chat.model_construct(id=chat_id, type="private")
        self._update_id = 0
        self._message_id = 500

    async def send(self, text: str) -> None:
        self._update_id += 1
        self._message_id += 1
        message = Message.model_construct(
            message_id=self._message_id,
            date=datetime.now(),
            chat=self.chat,
            from_user=self.user,
            text=text,
        )
        await self.dp.feed_update(
            self.bot, Update.model_construct(update_id=self._update_id, message=message)
        )

    async def send_photo(self) -> None:
        self._update_id += 1
        self._message_id += 1
        message = Message.model_construct(
            message_id=self._message_id,
            date=datetime.now(),
            chat=self.chat,
            from_user=self.user,
            photo=[
                PhotoSize.model_construct(
                    file_id="client-photo-1", file_unique_id="uniq-client", width=800, height=600
                )
            ],
        )
        await self.dp.feed_update(
            self.bot, Update.model_construct(update_id=self._update_id, message=message)
        )

    async def click(self, data: str) -> None:
        self._update_id += 1
        self._message_id += 1
        message = Message.model_construct(
            message_id=self._message_id,
            date=datetime.now(),
            chat=self.chat,
            text="предыдущий экран",
        )
        callback = CallbackQuery.model_construct(
            id=str(self._update_id),
            from_user=self.user,
            chat_instance="test",
            data=data,
            message=message,
        )
        await self.dp.feed_update(
            self.bot,
            Update.model_construct(update_id=self._update_id, callback_query=callback),
        )
