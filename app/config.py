from __future__ import annotations

from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from zoneinfo import ZoneInfo

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
PHOTO_DIR = BASE_DIR / "assets" / "photos"

_LOCAL_HOSTS = {"", "localhost", "127.0.0.1", "::1"}


def prepare_database_url(raw: str) -> tuple[str, dict[str, object]]:
    """Приводит DATABASE_URL к виду, понятному SQLAlchemy + asyncpg.

    Neon/Supabase/Render выдают `postgresql://...?sslmode=require`. SQLAlchemy
    ждёт драйвер в схеме, а asyncpg не понимает query-параметр `sslmode` —
    поэтому схема переписывается на `postgresql+asyncpg`, а режим SSL
    переносится в connect_args.
    """
    url = (raw or "").strip()
    if not url:
        return "", {}

    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            url = "postgresql+asyncpg://" + url[len(prefix) :]
            break

    if not url.startswith("postgresql+asyncpg://"):
        return url, {}

    parts = urlsplit(url)
    connect_args: dict[str, object] = {}
    kept: list[tuple[str, str]] = []
    for key, value in parse_qsl(parts.query, keep_blank_values=True):
        lowered = value.strip().lower()
        if key in {"sslmode", "ssl"}:
            connect_args["ssl"] = lowered not in {"disable", "allow", "false", "0", ""}
        elif key == "channel_binding":
            continue  # asyncpg сам договаривается о способе аутентификации
        else:
            kept.append((key, value))

    # Публичные облачные Postgres (Neon, Supabase) требуют TLS, даже если
    # в строке забыли указать sslmode.
    host = (parts.hostname or "").lower()
    if "ssl" not in connect_args and host not in _LOCAL_HOSTS:
        connect_args["ssl"] = True

    cleaned = urlunsplit(
        (parts.scheme, parts.netloc, parts.path, urlencode(kept), parts.fragment)
    )
    return cleaned, connect_args


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Основное
    bot_token: str = ""
    admin_ids: str = ""
    admin_chat_id: int | None = None

    # Инфраструктура
    database_url: str = ""
    timezone: str = "Europe/Moscow"
    log_level: str = "INFO"
    throttle_seconds: float = 0.4

    # Расписание
    schedule_mode: str = "manual"
    workdays: str = "0,1,2,3,4,5"
    work_start: str = "09:00"
    work_end: str = "19:00"
    slot_step_minutes: int = 60
    slot_days_ahead: int = 14
    max_days_ahead: int = 21

    # Напоминания
    reminder_hours: int = 24
    reminder_interval_seconds: int = 300

    # Контент по умолчанию (дальше меняется из админки)
    reviews_url: str = ""
    contacts_address: str = ""
    contacts_phone: str = ""
    contacts_hours: str = ""
    contacts_map_url: str = ""
    contacts_username: str = ""
    about_text: str = ""

    # Ограничения
    max_media_files: int = 10

    @field_validator("admin_chat_id", mode="before")
    @classmethod
    def _validate_chat_id(cls, value):
        if value in (None, "", 0, "0"):
            return None
        return value

    @field_validator("bot_token", mode="before")
    @classmethod
    def _strip_token(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("timezone")
    @classmethod
    def _check_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except Exception:
            return "Europe/Moscow"
        return value

    @field_validator("schedule_mode")
    @classmethod
    def _validate_mode(cls, value: str) -> str:
        value = value.strip().lower()
        return value if value in {"manual", "slots"} else "manual"

    @property
    def admins(self) -> list[int]:
        result: list[int] = []
        for part in self.admin_ids.replace(" ", "").split(","):
            if not part:
                continue
            try:
                result.append(int(part))
            except ValueError:
                continue
        return result

    @property
    def workday_numbers(self) -> set[int]:
        days: set[int] = set()
        for part in self.workdays.replace(" ", "").split(","):
            if part.isdigit() and 0 <= int(part) <= 6:
                days.add(int(part))
        return days or {0, 1, 2, 3, 4, 5}

    @property
    def db_url(self) -> str:
        if self.database_url:
            return prepare_database_url(self.database_url)[0]
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        return f"sqlite+aiosqlite:///{(DATA_DIR / 'bot.db').as_posix()}"

    @property
    def db_connect_args(self) -> dict[str, object]:
        if self.database_url:
            return prepare_database_url(self.database_url)[1]
        return {}

    @property
    def db_backend(self) -> str:
        return "postgres" if self.db_url.startswith("postgresql") else "sqlite"

    @property
    def admin_targets(self) -> list[int]:
        if self.admin_chat_id:
            return [self.admin_chat_id]
        return list(self.admins)


settings = Settings()
