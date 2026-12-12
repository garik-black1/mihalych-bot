from __future__ import annotations

import re

from app.utils.timeutil import today_local

_PHONE_ALLOWED = re.compile(r"[\d\s()+\-–—]+")
_YEAR_WORDS = {"не знаю", "нет", "не помню", "хз", "пропустить", "-"}


def clean_text(raw: str | None) -> str:
    return re.sub(r"\s+", " ", (raw or "").replace("\n", " ")).strip()


def clean_car(raw: str | None) -> str | None:
    text = clean_text(raw)
    if not (2 <= len(text) <= 80):
        return None
    if not re.search(r"[A-Za-zА-Яа-яЁё0-9]", text):
        return None
    return text


def parse_year(raw: str | None) -> int | None:
    """Возвращает год или None, если клиент не знает. Кидает ValueError при мусоре."""
    text = clean_text(raw).lower()
    if not text or text in _YEAR_WORDS:
        return None
    digits = re.sub(r"\D", "", text)
    if len(digits) != 4:
        raise ValueError("year")
    year = int(digits)
    current = today_local().year
    if not (1950 <= year <= current + 1):
        raise ValueError("year")
    return year


def clean_problem(raw: str | None) -> str:
    return (raw or "").strip()[:800]


def clean_name(raw: str | None) -> str | None:
    text = clean_text(raw)
    if not (2 <= len(text) <= 50):
        return None
    if not re.search(r"[A-Za-zА-Яа-яЁё]", text):
        return None
    return text


def normalize_phone(raw: str | None) -> str | None:
    text = (raw or "").strip()
    if not text or not _PHONE_ALLOWED.fullmatch(text):
        return None
    digits = re.sub(r"\D", "", text)
    if len(digits) == 11 and digits[0] in {"7", "8"}:
        return f"+7{digits[1:]}"
    if len(digits) == 10:
        return f"+7{digits}"
    if 11 <= len(digits) <= 15:
        return f"+{digits}"
    return None


def format_phone(phone: str | None) -> str:
    if not phone:
        return "не указан"
    digits = re.sub(r"\D", "", phone)
    if len(digits) == 11 and digits[0] == "7":
        return f"+7 {digits[1:4]} {digits[4:7]}-{digits[7:9]}-{digits[9:11]}"
    return phone


def tg_username(username: str | None) -> str | None:
    if not username:
        return None
    username = username.strip().lstrip("@")
    return username or None
