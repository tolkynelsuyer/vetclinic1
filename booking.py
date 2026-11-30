"""Правила расписания, свободные слоты и переходы статусов."""
from datetime import date, datetime, timedelta

import psycopg
from flask import current_app

from ..database import appointments, doctors, pets, services
from ..utils import FormError, clinic_now


def last_bookable_day():
    return clinic_now().date() + timedelta(days=current_app.config["BOOKING_HORIZON_DAYS"])


def compute_slots(day, hours, busy, duration_min, earliest, step_min):
    """Чистая функция: все возможные начала приёма за один день."""
    if hours is None:
        return []
    duration, step = timedelta(minutes=duration_min), timedelta(minutes=step_min)
    blocked = [(b["starts_at"], b["ends_at"]) for b in busy]
    if hours["break_start"]:
        blocked.append((datetime.combine(day, hours["break_start"]),
                        datetime.combine(day, hours["break_end"])))
    current, closing = datetime.combine(day, hours["start_time"]), datetime.combine(day, hours["end_time"])
    result = []
    while current + duration <= closing:
        if current >= earliest and not any(current < end and current + duration > start
                                           for start, end in blocked):
            result.append(current)
        current += step
    return result


def free_slots_range(doctor_id, service, first, last):
    """Свободные слоты по дням в интервале [first, last] с минимумом запросов к БД."""
    today = clinic_now().date()
    first, last = max(first, today), min(last, last_bookable_day())
    if first > last:
        return {}
    hours = doctors.schedule(doctor_id)
    off = {row["day"] for row in doctors.days_off(doctor_id, first)}
    busy = appointments.busy_intervals(
        doctor_id, datetime.combine(first, datetime.min.time()),
        datetime.combine(last + timedelta(days=1), datetime.min.time()))
    earliest = clinic_now() + timedelta(minutes=current_app.config["BOOKING_LEAD_MINUTES"])
    result, day = {}, first
    while day <= last:
        if day not in off:
            slots = compute_slots(day, hours.get(day.weekday()),
                                  [b for b in busy if b["starts_at"].date() == day],
                                  service["duration_min"], earliest,
                                  current_app.config["SLOT_STEP_MINUTES"])
            if slots:
                result[day] = slots
        day += timedelta(days=1)
    return result


def validate_choice(doctor_id, service_id):
    """Проверяет, что врач и услуга доступны и совместимы."""
    doctor, service = doctors.get(doctor_id), services.get(service_id)
    if not doctor or not doctor["is_active"]:
        raise FormError("Выбранный врач сейчас не ведёт приём.")
    if not service or not service["is_active"]:
        raise FormError("Выбранная услуга сейчас недоступна.")
    if service_id not in doctors.service_ids(doctor_id):
        raise FormError("Этот врач не оказывает выбранную услугу.")
    return doctor, service


def book(client_id, pet_id, doctor_id, service_id, day_text, time_text, comment):
    if not pets.get_owned(pet_id, client_id):
        raise FormError("Выберите своего питомца.")
    _, service = validate_choice(doctor_id, service_id)
    try:
        day = date.fromisoformat(day_text)
        starts = datetime.combine(day, datetime.strptime(time_text, "%H:%M").time())
    except (ValueError, TypeError):
        raise FormError("Выберите дату и время приёма.") from None
    if starts not in free_slots_range(doctor_id, service, day, day).get(day, []):
        raise FormError("Это время уже недоступно. Выберите другое.")
    try:
        return appointments.create(client_id, pet_id, doctor_id, service_id, starts,
                                   starts + timedelta(minutes=service["duration_min"]),
                                   service["price"], comment)
    except psycopg.errors.ExclusionViolation:
        # Кто-то занял время между проверкой и записью, либо у питомца уже есть приём.
        raise FormError("Это время пересекается с другой записью врача или питомца. "
                        "Выберите другое.") from None


def allowed_transitions(appointment, role):
    """Какие новые статусы доступны роли прямо сейчас."""
    status, started = appointment["status"], appointment["starts_at"] <= clinic_now()
    if role == "client":
        return ["cancelled"] if status in appointments.ACTIVE and not started else []
    if status == "pending":
        options = [] if started else ["confirmed"]
        options.append("rejected")
    elif status == "confirmed":
        options = ["completed", "no_show"] if started else []
    else:
        return []
    if role == "admin":
        options.append("cancelled")
    return options


def apply_status(appointment, new_status, role, note=""):
    if new_status not in allowed_transitions(appointment, role):
        raise FormError("Такое изменение статуса сейчас недоступно.")
    if new_status == "completed" and not appointment["diagnosis"]:
        raise FormError("Чтобы завершить приём, сначала сохраните диагноз.")
    if not appointments.change_status(appointment["id"], appointment["status"], new_status, note):
        raise FormError("Статус уже изменился. Обновите страницу.")
