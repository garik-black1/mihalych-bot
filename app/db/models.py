from __future__ import annotations

from datetime import UTC, date, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utcnow() -> datetime:
    """Наивный UTC — так одинаково хранится в SQLite и PostgreSQL."""
    return datetime.now(UTC).replace(tzinfo=None)


class BookingStatus:
    PENDING = "pending"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    CANCELLED = "cancelled"
    COMPLETED = "completed"

    ALL = (PENDING, CONFIRMED, REJECTED, CANCELLED, COMPLETED)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    tg_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    username: Mapped[str | None] = mapped_column(String(64))
    first_name: Mapped[str | None] = mapped_column(String(128))
    phone: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    bookings: Mapped[list[Booking]] = relationship(back_populates="user")
    questions: Mapped[list[Question]] = relationship(back_populates="user")


class ServiceCategory(Base):
    __tablename__ = "service_categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(80))
    emoji: Mapped[str] = mapped_column(String(8), default="")
    sort: Mapped[int] = mapped_column(Integer, default=100)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    services: Mapped[list[Service]] = relationship(
        back_populates="category", order_by="Service.sort"
    )


class Service(Base):
    __tablename__ = "services"

    id: Mapped[int] = mapped_column(primary_key=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("service_categories.id"))
    title: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, default="")
    price_text: Mapped[str] = mapped_column(String(80), default="Цена уточняется")
    photo_key: Mapped[str | None] = mapped_column(String(64))
    sort: Mapped[int] = mapped_column(Integer, default=100)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    category: Mapped[ServiceCategory] = relationship(back_populates="services")


class Slot(Base):
    """Конкретный слот расписания. Один слот — максимум одна запись."""

    __tablename__ = "slots"
    __table_args__ = (UniqueConstraint("day", "time", name="uq_slot_day_time"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    day: Mapped[date] = mapped_column(Date, index=True)
    time: Mapped[str] = mapped_column(String(5))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Booking(Base):
    __tablename__ = "bookings"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)

    service_id: Mapped[int | None] = mapped_column(ForeignKey("services.id"))
    service_title: Mapped[str] = mapped_column(String(120), default="Консультация")

    car: Mapped[str] = mapped_column(String(100))
    car_year: Mapped[int | None] = mapped_column(Integer)
    problem: Mapped[str] = mapped_column(Text, default="")

    preferred_date: Mapped[date | None] = mapped_column(Date, index=True)
    preferred_time: Mapped[str | None] = mapped_column(String(5))

    # В режиме slots запись жёстко привязана к слоту (unique = защита от гонок)
    slot_id: Mapped[int | None] = mapped_column(ForeignKey("slots.id"), unique=True)

    status: Mapped[str] = mapped_column(String(16), default=BookingStatus.PENDING, index=True)
    source: Mapped[str] = mapped_column(String(16), default="new")

    client_name: Mapped[str] = mapped_column(String(80))
    client_phone: Mapped[str] = mapped_column(String(32))

    reject_reason: Mapped[str] = mapped_column(String(300), default="")
    admin_note: Mapped[str] = mapped_column(Text, default="")
    reminded: Mapped[bool] = mapped_column(Boolean, default=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime)

    user: Mapped[User] = relationship(back_populates="bookings")
    media: Mapped[list[BookingMedia]] = relationship(
        back_populates="booking", cascade="all, delete-orphan", order_by="BookingMedia.position"
    )
    events: Mapped[list[BookingEvent]] = relationship(
        back_populates="booking", cascade="all, delete-orphan"
    )

    @property
    def status_title(self) -> str:
        return {
            BookingStatus.PENDING: "на рассмотрении",
            BookingStatus.CONFIRMED: "подтверждена",
            BookingStatus.REJECTED: "отклонена",
            BookingStatus.CANCELLED: "отменена",
            BookingStatus.COMPLETED: "выполнена",
        }.get(self.status, self.status)


class BookingMedia(Base):
    __tablename__ = "booking_media"

    id: Mapped[int] = mapped_column(primary_key=True)
    booking_id: Mapped[int] = mapped_column(ForeignKey("bookings.id", ondelete="CASCADE"))
    file_id: Mapped[str] = mapped_column(String(255))
    kind: Mapped[str] = mapped_column(String(12), default="photo")
    position: Mapped[int] = mapped_column(Integer, default=0)

    booking: Mapped[Booking] = relationship(back_populates="media")


class BookingEvent(Base):
    __tablename__ = "booking_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    booking_id: Mapped[int] = mapped_column(ForeignKey("bookings.id", ondelete="CASCADE"))
    action: Mapped[str] = mapped_column(String(32))
    actor_id: Mapped[int | None] = mapped_column(BigInteger)
    note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    booking: Mapped[Booking] = relationship(back_populates="events")


class Question(Base):
    __tablename__ = "questions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    text: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(16), default="new", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    answered_at: Mapped[datetime | None] = mapped_column(DateTime)

    user: Mapped[User] = relationship(back_populates="questions")
    media: Mapped[list[QuestionMedia]] = relationship(
        back_populates="question", cascade="all, delete-orphan", order_by="QuestionMedia.id"
    )


class QuestionMedia(Base):
    __tablename__ = "question_media"

    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id", ondelete="CASCADE"))
    file_id: Mapped[str] = mapped_column(String(255))
    kind: Mapped[str] = mapped_column(String(12), default="photo")

    question: Mapped[Question] = relationship(back_populates="media")


class PortfolioItem(Base):
    __tablename__ = "portfolio"

    id: Mapped[int] = mapped_column(primary_key=True)
    file_id: Mapped[str | None] = mapped_column(String(255))
    photo_key: Mapped[str | None] = mapped_column(String(64))
    caption: Mapped[str] = mapped_column(String(200), default="")
    sort: Mapped[int] = mapped_column(Integer, default=100)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Setting(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")
