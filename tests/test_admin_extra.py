from __future__ import annotations

from sqlalchemy import select

from app.db.models import Booking, BookingStatus, Question, Service
from tests.fake_telegram import FakeBot, Harness


async def _create_simple_booking(client: Harness, service_id: int) -> None:
    await client.click(f"bk:svc:{service_id}")
    await client.send("Ford Focus")
    await client.click("bk:skip_year")
    await client.click("bk:skip_problem")
    await client.click("bk:media_skip")
    await client.click("bk:d:asap")
    await client.send("Анна")
    await client.send("+7 900 555-44-33")
    await client.click("bk:submit")


async def test_admin_rejects_booking_with_reason(env, dispatcher):
    maker, service_id, _, _ = env
    bot = FakeBot()
    client = Harness(bot, dispatcher, user_id=201, chat_id=201)
    admin = Harness(bot, dispatcher, user_id=900, chat_id=900)

    await _create_simple_booking(client, service_id)
    async with maker() as session:
        booking_id = int(await session.scalar(select(Booking.id)))

    await admin.click(f"adm:no:{booking_id}")
    assert "Отклонение заявки" in bot.last_text()

    await admin.send("Нет свободных мест в этот день")
    async with maker() as session:
        fresh = await session.get(Booking, booking_id)
        assert fresh.status == BookingStatus.REJECTED
        assert "свободных" in fresh.reject_reason

    assert "ЗАЯВКА ОТКЛОНЕНА" in bot.texts().__str__()
    assert "Отклонено" in bot.texts().__str__()


async def test_admin_adds_service(env, dispatcher):
    maker, _, category_id, _ = env
    bot = FakeBot()
    admin = Harness(bot, dispatcher, user_id=900, chat_id=900)

    await admin.click("adm:svc")
    await admin.click("adm:svc_add")
    await admin.click(f"adm:svc_newcat:{category_id}")
    await admin.send("Тестовая услуга")
    await admin.send("Проверка добавления из админки")
    await admin.send("1 000 ₽")

    async with maker() as session:
        service = await session.scalar(
            select(Service).where(Service.title == "Тестовая услуга")
        )
        assert service is not None
        assert service.price_text == "1 000 ₽"
        assert service.is_active is True


async def test_client_question_with_photo(env, dispatcher):
    maker, _, _, _ = env
    bot = FakeBot()
    client = Harness(bot, dispatcher, user_id=202, chat_id=202)
    admin = Harness(bot, dispatcher, user_id=900, chat_id=900)

    await client.click("ask")
    await client.click("ask:start")
    await client.send("Стучит справа на кочках, что проверить?")
    assert "Вложение" in bot.last_text()

    await client.send_photo()
    assert "Принято файлов: <b>1</b>" in bot.last_text()

    await client.click("ask:send")
    assert "ВОПРОС ОТПРАВЛЕН" in bot.texts().__str__()
    assert "ВОПРОС ОТ КЛИЕНТА" in bot.texts().__str__()

    async with maker() as session:
        question = await session.scalar(select(Question))
        assert question is not None
        question_id = question.id

    await admin.click("adm:questions")
    assert "ВОПРОСЫ" in bot.last_text()
    await admin.click(f"adm:q:{question_id}")
    assert "ВОПРОС ОТ КЛИЕНТА" in bot.last_text()
    await admin.click(f"adm:qdone:{question_id}")

    async with maker() as session:
        assert (await session.get(Question, question_id)).status == "answered"
