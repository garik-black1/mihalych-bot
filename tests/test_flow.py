from __future__ import annotations

from datetime import timedelta

from sqlalchemy import func, select

from app.db.models import Booking, BookingMedia, BookingStatus
from app.utils.timeutil import today_local
from tests.fake_telegram import FakeBot, Harness


async def test_full_booking_flow_with_admin_confirmation(env, dispatcher):
    maker, service_id, category_id, service_title = env
    bot = FakeBot()
    client = Harness(bot, dispatcher, user_id=101, chat_id=101)

    await client.send("/start")
    assert "АВТОСЕРВИС" in bot.last_text()

    await client.click("services")
    assert "НАШИ УСЛУГИ" in bot.last_text()

    await client.click(f"svc:cat:{category_id}")
    assert "Выбери услугу" in bot.last_text()

    await client.click(f"svc:{service_id}")
    assert service_title in bot.last_text()

    await client.click(f"bk:svc:{service_id}")
    assert "Шаг 1 из 6" in bot.last_text()

    await client.send("BMW X5")
    assert "Год выпуска" in bot.last_text()

    await client.click("bk:skip_year")
    assert "Что беспокоит" in bot.last_text()

    await client.send("Стук при движении на неровностях")
    assert "Фото и видео" in bot.last_text()

    await client.send_photo()
    assert "Принято: <b>1</b>" in bot.last_text()

    await client.click("bk:media_done")
    assert "Когда удобно" in bot.last_text()

    day = (today_local() + timedelta(days=1)).isoformat()
    await client.click(f"bk:d:{day}")
    assert "Желаемое время" in bot.last_text()

    await client.click("bk:t:10:00")
    assert "Как к тебе обращаться" in bot.last_text()

    await client.send("Иван")
    assert "Телефон" in bot.last_text()

    await client.send("+7 900 123-45-67")
    assert "ПРОВЕРЬ ЗАЯВКУ" in bot.last_text()

    await client.click("bk:submit")
    assert bot.has("ЗАЯВКА ПРИНЯТА")
    assert "НОВАЯ ЗАЯВКА" in bot.texts().__str__()

    async with maker() as session:
        booking = await session.scalar(select(Booking))
        booking_id = booking.id

    assert booking is not None
    assert booking.status == BookingStatus.PENDING
    assert booking.client_name == "Иван"
    assert booking.client_phone == "+79001234567"
    assert booking.preferred_time == "10:00"

    async with maker() as session:
        media_count = await session.scalar(
            select(func.count(BookingMedia.id)).where(BookingMedia.booking_id == booking_id)
        )
    assert media_count == 1
    assert any(
        name == "send_photo" and payload.get("chat_id") == 900
        for name, payload in bot.calls
    ), "админу должно уйти вложение заявки"

    # Повторное нажатие «отправить» не создаёт вторую заявку
    await client.click("bk:submit")
    async with maker() as session:
        count = len((await session.scalars(select(Booking))).all())
    assert count == 1

    admin = Harness(bot, dispatcher, user_id=900, chat_id=900)
    await admin.click(f"adm:ok:{booking_id}")
    assert "ПОДТВЕРЖДЕНА" in bot.texts().__str__()

    async with maker() as session:
        fresh = await session.get(Booking, booking_id)
        assert fresh.status == BookingStatus.CONFIRMED


async def test_cancel_and_reschedule_flow(env, dispatcher):
    maker, service_id, _, _ = env
    bot = FakeBot()
    client = Harness(bot, dispatcher, user_id=102, chat_id=102)

    await client.click(f"bk:svc:{service_id}")
    await client.send("Lada Vesta")
    await client.click("bk:skip_year")
    await client.send("Не заводится")
    await client.click("bk:media_skip")
    await client.click("bk:d:asap")
    await client.send("Пётр")
    await client.send("89001234567")
    await client.click("bk:submit")
    assert bot.has("ЗАЯВКА ПРИНЯТА")

    async with maker() as session:
        booking = await session.scalar(select(Booking))
        booking_id = booking.id

    await client.click("my")
    assert "МОИ ЗАЯВКИ" in bot.last_text()

    await client.click(f"my:cancel:{booking_id}")
    assert "Отменить заявку?" in bot.last_text()

    await client.click(f"my:cancel_yes:{booking_id}")
    async with maker() as session:
        assert (await session.get(Booking, booking_id)).status == BookingStatus.CANCELLED

    # Новая заявка после отмены (дубль не блокируется)
    await client.click(f"bk:svc:{service_id}")
    await client.send("Lada Vesta")
    await client.click("bk:skip_year")
    await client.click("bk:skip_problem")
    await client.click("bk:media_skip")
    await client.click("bk:d:asap")
    await client.send("Пётр")
    await client.send("+7 900 123-45-67")
    await client.click("bk:submit")

    async with maker() as session:
        items = (await session.scalars(select(Booking))).all()
        assert len(items) == 2
        active = [item for item in items if item.status == BookingStatus.PENDING]
        reschedule_id = active[0].id

    await client.click(f"my:{reschedule_id}")
    assert "ЗАЯВКА" in bot.last_text()
    await client.click(f"my:move:{reschedule_id}")
    assert "Перенос записи" in bot.last_text()

    new_day = (today_local() + timedelta(days=2)).isoformat()
    await client.click(f"mv:d:{new_day}")
    assert "Желаемое время" in bot.last_text()
    await client.click("mv:t:11:00")

    async with maker() as session:
        moved = await session.get(Booking, reschedule_id)
        assert moved.preferred_date.isoformat() == new_day
        assert moved.preferred_time == "11:00"
        assert moved.status == BookingStatus.PENDING

    assert "ПЕРЕНОС" in bot.texts().__str__()


async def test_clients_cannot_open_admin_panel(env, dispatcher):
    bot = FakeBot()
    client = Harness(bot, dispatcher, user_id=103, chat_id=103)
    await client.click("adm:panel")
    assert "только администратору" in bot.texts().__str__()

    await client.send("/admin")
    assert "только администратору" in bot.last_text()


async def test_admin_services_settings_and_gallery(env, dispatcher):
    maker, service_id, _, _ = env
    from app.db.models import PortfolioItem, Service
    from app.services import settings_store

    bot = FakeBot()
    admin = Harness(bot, dispatcher, user_id=900, chat_id=900)

    await admin.send("/admin")
    assert "АДМИН-ПАНЕЛЬ" in bot.last_text()

    await admin.click("adm:stats")
    assert "СТАТИСТИКА" in bot.last_text()

    await admin.click("adm:svc")
    await admin.click(f"adm:svc_toggle:{service_id}")
    async with maker() as session:
        assert (await session.get(Service, service_id)).is_active is False

    await admin.click(f"adm:svc_toggle:{service_id}")
    await admin.click(f"adm:svc_price:{service_id}")
    await admin.send("от 2 000 ₽")
    async with maker() as session:
        assert (await session.get(Service, service_id)).price_text == "от 2 000 ₽"

    await admin.click("adm:set")
    assert "НАСТРОЙКИ" in bot.last_text()
    await admin.click("adm:set_edit:contacts_phone")
    await admin.send("+7 900 000-00-00")
    async with maker() as session:
        assert await settings_store.get_value(session, "contacts_phone") == "+79000000000"

    await admin.click("adm:works")
    await admin.click("adm:work_add")
    await admin.send_photo()
    assert "Подпись к фото" in bot.last_text()
    await admin.send("Тестовое фото из сервиса")
    assert "Фото добавлено" in bot.texts().__str__()

    async with maker() as session:
        total = await session.scalar(select(func.count(PortfolioItem.id)))
    assert total == 7

    client = Harness(bot, dispatcher, user_id=104, chat_id=104)
    await client.click("works:0")
    assert "НАШИ РАБОТЫ" in bot.last_text()



