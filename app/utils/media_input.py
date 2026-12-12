from __future__ import annotations

from aiogram.types import Message


def extract_media(message: Message) -> tuple[str | None, str | None]:
    """Возвращает (kind, file_id) для поддерживаемых вложений."""
    if message.photo:
        return "photo", message.photo[-1].file_id
    if message.video:
        return "video", message.video.file_id
    if message.document:
        mime = (message.document.mime_type or "").lower()
        if mime.startswith("image/") or mime.startswith("video/"):
            return "document", message.document.file_id
    return None, None
