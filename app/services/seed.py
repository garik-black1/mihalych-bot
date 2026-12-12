from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    PortfolioItem,
    Service,
    ServiceCategory,
)
from app.services import settings_store

CATEGORIES: list[tuple[str, str]] = [
    ("Диагностика", "🔍"),
    ("Техническое обслуживание", "🛠"),
    ("Двигатель", "⚙️"),
    ("Подвеска и тормоза", "🛞"),
    ("Электрика", "🔌"),
    ("Детейлинг", "✨"),
]

SERVICES: dict[str, list[tuple[str, str, str]]] = {
    "Диагностика": [
        (
            "Диагностика неисправности",
            "Считаем ошибки, проверим ходовую и подкапотное пространство, "
            "назовём вероятные причины.",
            "assembly",
        ),
    ],
    "Техническое обслуживание": [
        (
            "Плановое техническое обслуживание",
            "Замена масла, фильтров и расходников по регламенту автомобиля.",
            "garage",
        ),
        (
            "Замена ремня ГРМ",
            "Проверка состояния и замена ремня с роликами.",
            "mechanic",
        ),
    ],
    "Двигатель": [
        (
            "Ремонт двигателя",
            "Разбор, дефектовка и сборка — с объяснением, что и зачем меняем.",
            "assembly",
        ),
        (
            "Поиск течей и посторонних звуков",
            "Ищем причину, а не следствие: течи, стуки, вибрации.",
            "hemi",
        ),
    ],
    "Подвеска и тормоза": [
        (
            "Ремонт подвески",
            "Диагностика и замена изношенных элементов подвески.",
            "mechanic",
        ),
        (
            "Тормозная система",
            "Колодки, диски, суппорты, тормозная жидкость.",
            "garage",
        ),
    ],
    "Электрика": [
        (
            "Автоэлектрика",
            "Поиск неисправностей проводки, датчиков и электроники.",
            "hemi",
        ),
    ],
    "Детейлинг": [
        (
            "Мойка и детейлинг",
            "Аккуратная мойка и уход за кузовом.",
            "detailing",
        ),
    ],
}

# Оригинальные фото заказчика. Подписи описывают сцену, а не выдуманные работы.
PORTFOLIO: list[tuple[str, str]] = [
    ("garage", "В цеху: Mustang на подъёмнике, агрегаты на виду"),
    ("mechanic", "Работа с двигателем: руками, а не догадками"),
    ("assembly", "Сборка блока цилиндров — аккуратность решает"),
    ("detailing", "Детейлинг: подготовка кузова к мойке"),
    ("hemi", "Моторный отсек HEMI — знакомая территория"),
    ("humor", "Иногда двигатель приходится нести на себе 😄"),
]


async def seed_settings(session: AsyncSession) -> None:
    await settings_store.seed_defaults(session)


async def seed_catalog(session: AsyncSession) -> None:
    existing = await session.scalar(select(func.count(ServiceCategory.id)))
    if existing:
        return

    for index, (title, emoji) in enumerate(CATEGORIES, start=1):
        category = ServiceCategory(title=title, emoji=emoji, sort=index * 10)
        session.add(category)
        await session.flush()

        for order, (service_title, description, photo_key) in enumerate(
            SERVICES.get(title, []), start=1
        ):
            session.add(
                Service(
                    category_id=category.id,
                    title=service_title,
                    description=description,
                    price_text="Цена уточняется",
                    photo_key=photo_key,
                    sort=order * 10,
                )
            )
    await session.flush()


async def seed_portfolio(session: AsyncSession) -> None:
    existing = await session.scalar(select(func.count(PortfolioItem.id)))
    if existing:
        return
    for index, (photo_key, caption) in enumerate(PORTFOLIO, start=1):
        session.add(
            PortfolioItem(photo_key=photo_key, caption=caption, sort=index * 10, is_active=True)
        )
    await session.flush()


async def seed_all(session: AsyncSession) -> None:
    await seed_settings(session)
    await seed_catalog(session)
    await seed_portfolio(session)
