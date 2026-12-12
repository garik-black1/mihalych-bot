from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Setting

_PREFIX = "photo:"


async def cached_file_id(session: AsyncSession, photo_key: str) -> str | None:
    row = await session.get(Setting, f"{_PREFIX}{photo_key}")
    return row.value if row and row.value else None


async def remember_file_id(session: AsyncSession, photo_key: str, file_id: str) -> None:
    key = f"{_PREFIX}{photo_key}"
    row = await session.get(Setting, key)
    if row is None:
        session.add(Setting(key=key, value=file_id))
    elif row.value != file_id:
        row.value = file_id
    await session.flush()


async def forget_file_id(session: AsyncSession, photo_key: str) -> None:
    row = await session.get(Setting, f"{_PREFIX}{photo_key}")
    if row is not None:
        await session.delete(row)
        await session.flush()
