import pytest

from app.utils import texts
from app.utils.timeutil import fmt_when, parse_date_input, parse_hhmm
from app.utils.validators import (
    clean_car,
    clean_name,
    normalize_phone,
    parse_year,
)


@pytest.mark.parametrize(
    "raw",
    [
        "8 900 123-45-67",
        "+7 (900) 123 45 67",
        "79001234567",
        "9001234567",
    ],
)
def test_phone_normalized(raw):
    assert normalize_phone(raw) == "+79001234567"


def test_phone_rejects_garbage():
    assert normalize_phone("12345") is None
    assert normalize_phone("позвоните мне") is None
    assert normalize_phone("") is None


def test_car_and_name():
    assert clean_car("  BMW   X5 ") == "BMW X5"
    assert clean_car("x") is None
    assert clean_name("Иван") == "Иван"
    assert clean_name("12") is None


def test_year():
    assert parse_year("2018") == 2018
    assert parse_year("не знаю") is None
    with pytest.raises(ValueError):
        parse_year("1800")
    with pytest.raises(ValueError):
        parse_year("20")


def test_time_parsing():
    assert parse_hhmm("15:30").strftime("%H:%M") == "15:30"
    assert parse_hhmm("25:00") is None
    assert parse_hhmm("abc") is None


def test_escaping_user_text():
    html = texts.home("<script>")
    assert "<script>" not in html
    assert "&lt;script&gt;" in html


def test_when_formatting():
    assert fmt_when(None, None) == "как можно скорее"
