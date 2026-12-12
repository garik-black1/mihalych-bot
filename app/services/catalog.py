from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Service, ServiceCategory


async def active_categories(session: AsyncSession) -> list[ServiceCategory]:
    result = await session.scalars(
        select(ServiceCategory)
        .where(ServiceCategory.is_active.is_(True))
        .order_by(ServiceCategory.sort, ServiceCategory.id)
    )
    return list(result)


async def all_categories(session: AsyncSession) -> list[ServiceCategory]:
    result = await session.scalars(
        select(ServiceCategory).order_by(ServiceCategory.sort, ServiceCategory.id)
    )
    return list(result)


async def services_by_category(session: AsyncSession, category_id: int) -> list[Service]:
    result = await session.scalars(
        select(Service)
        .where(Service.category_id == category_id, Service.is_active.is_(True))
        .order_by(Service.sort, Service.id)
    )
    return list(result)


async def active_services(session: AsyncSession, limit: int | None = None) -> list[Service]:
    query = (
        select(Service)
        .where(Service.is_active.is_(True))
        .order_by(Service.sort, Service.id)
    )
    if limit:
        query = query.limit(limit)
    result = await session.scalars(query)
    return list(result)


async def all_services(session: AsyncSession) -> list[Service]:
    result = await session.scalars(select(Service).order_by(Service.sort, Service.id))
    return list(result)


async def get_service(session: AsyncSession, service_id: int) -> Service | None:
    return await session.get(Service, service_id)


async def get_category(session: AsyncSession, category_id: int) -> ServiceCategory | None:
    return await session.get(ServiceCategory, category_id)


async def counters(session: AsyncSession) -> tuple[int, int]:
    categories = await session.scalar(
        select(func.count(ServiceCategory.id)).where(ServiceCategory.is_active.is_(True))
    )
    services = await session.scalar(select(func.count(Service.id)).where(Service.is_active.is_(True)))
    return int(categories or 0), int(services or 0)


async def next_service_sort(session: AsyncSession) -> int:
    value = await session.scalar(select(func.max(Service.sort)))
    return int(value or 100) + 10


async def create_service(
    session: AsyncSession,
    *,
    category_id: int,
    title: str,
    description: str,
    price_text: str,
) -> Service:
    service = Service(
        category_id=category_id,
        title=title,
        description=description,
        price_text=price_text or "Цена уточняется",
        sort=await next_service_sort(session),
    )
    session.add(service)
    await session.flush()
    return service


async def toggle_service(session: AsyncSession, service: Service) -> bool:
    service.is_active = not service.is_active
    await session.flush()
    return service.is_active


async def set_service_price(session: AsyncSession, service: Service, price_text: str) -> None:
    service.price_text = price_text.strip()[:80] or "Цена уточняется"
    await session.flush()
