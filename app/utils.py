"""Форматирование, справочники и проверка данных форм."""
import re
from datetime import datetime
from zoneinfo import ZoneInfo

from flask import current_app

from .services.icons import icon

STATUSES = {
    "pending": "Ожидает подтверждения", "confirmed": "Подтверждён", "completed": "Завершён",
    "cancelled": "Отменён", "rejected": "Отклонён", "no_show": "Неявка",
}
ROLES = {"client": "Клиент", "doctor": "Доктор", "admin": "Администратор"}
SEXES = {"male": "Мальчик", "female": "Девочка"}
SPECIES = ["Собака", "Кошка", "Кролик", "Птица", "Грызун", "Рептилия", "Другое"]
WEEKDAYS = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]
WEEKDAYS_SHORT = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
MONTHS = ["января", "февраля", "марта", "апреля", "мая", "июня",
          "июля", "августа", "сентября", "октября", "ноября", "декабря"]


def clinic_now():
    """Текущее местное время клиники без tzinfo (так же хранится время приёмов)."""
    zone = ZoneInfo(current_app.config["CLINIC_TIMEZONE"])
    return datetime.now(zone).replace(tzinfo=None, second=0, microsecond=0)


def format_date(value):
    return f"{value.day} {MONTHS[value.month - 1]} {value.year}"


def format_money(value):
    return f"{int(value):,}".replace(",", " ") + " ₸"


def plural(number, one, few, many):
    if number % 10 == 1 and number % 100 != 11:
        return one
    if 2 <= number % 10 <= 4 and not 12 <= number % 100 <= 14:
        return few
    return many


def format_age(value):
    value = float(value)
    if value != int(value):
        return f"{value:g}".replace(".", ",") + " года"
    return f"{int(value)} {plural(int(value), 'год', 'года', 'лет')}"


def initials(name):
    return "".join(part[0] for part in name.split()[:2]).upper()


class FormError(ValueError):
    pass


def text_field(form, name, label, max_length=120, required=True, min_length=1):
    value = (form.get(name) or "").strip().replace("\x00", "")
    if not value:
        if required:
            raise FormError(f"Заполните поле «{label}».")
        return ""
    if len(value) < min_length:
        raise FormError(f"Поле «{label}»: минимум {min_length} символа.")
    if len(value) > max_length:
        raise FormError(f"Поле «{label}»: не больше {max_length} символов.")
    return value


def int_field(form, name, label, low, high):
    try:
        value = int((form.get(name) or "").strip())
    except ValueError:
        raise FormError(f"Поле «{label}»: введите целое число.") from None
    if not low <= value <= high:
        raise FormError(f"Поле «{label}»: значение от {low} до {high}.")
    return value


def email_field(form, name="email"):
    value = text_field(form, name, "Email", 254).lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
        raise FormError("Введите корректный email.")
    return value


def phone_field(form, name="phone", required=True):
    value = text_field(form, name, "Телефон", 30, required)
    if value and (not re.fullmatch(r"[+\d\s()\-]+", value) or len(re.sub(r"\D", "", value)) < 10):
        raise FormError("Введите телефон полностью, например +7 (700) 123-45-67.")
    return value


def password_field(form, name="password"):
    value = form.get(name) or ""
    if not 8 <= len(value) <= 128 or not re.search(r"[^\W\d_]", value) or not re.search(r"\d", value):
        raise FormError("Пароль: от 8 до 128 символов, хотя бы одна буква и одна цифра.")
    return value


def init_app(app):
    app.jinja_env.filters.update(date_ru=format_date, money=format_money,
                                 age=format_age, initials=initials)
    app.jinja_env.globals.update(
        STATUSES=STATUSES, ROLES=ROLES, SEXES=SEXES, SPECIES=SPECIES, WEEKDAYS=WEEKDAYS,
        WEEKDAYS_SHORT=WEEKDAYS_SHORT, icon=icon, plural=plural, clinic=app.config["CLINIC"])
