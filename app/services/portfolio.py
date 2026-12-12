from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import PortfolioItem


async def active_items(session: AsyncSession) -> list[PortfolioItem]:
    result = await session.scalars(
        select(PortfolioItem)
        .where(PortfolioItem.is_active.is_(True))
        .order_by(PortfolioItem.sort, PortfolioItem.id)
    )
    return list(result)


async def all_items(session: AsyncSession) -> list[PortfolioItem]:
    result = await session.scalars(
        select(PortfolioItem).order_by(PortfolioItem.sort, PortfolioItem.id)
    )
    return list(result)


async def get_item(session: AsyncSession, item_id: int) -> PortfolioItem | None:
    return await session.get(PortfolioItem, item_id)


async def create_item(session: AsyncSession, file_id: str, caption: str) -> PortfolioItem:
    value = await session.scalar(select(func.max(PortfolioItem.sort)))
    item = PortfolioItem(
        file_id=file_id,
        caption=caption[:200] or "Фото из мастерской",
        sort=int(value or 100) + 10,
        is_active=True,
    )
    session.add(item)
    await session.flush()
    return item


async def toggle_item(session: AsyncSession, item: PortfolioItem) -> bool:
    item.is_active = not item.is_active
    await session.flush()
    return item.is_active


async def delete_item(session: AsyncSession, item: PortfolioItem) -> None:
    await session.delete(item)
    await session.flush()


async def active_count(session: AsyncSession) -> int:
    value = await session.scalar(
        select(func.count(PortfolioItem.id)).where(PortfolioItem.is_active.is_(True))
    )
    return int(value or 0)
