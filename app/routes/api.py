"""JSON для календаря записи. Доступно только клиентам."""
import calendar
from datetime import date

from flask import Blueprint, jsonify, request

from ..security import role_required
from ..services import booking
from ..utils import FormError

bp = Blueprint("api", __name__, url_prefix="/api")


def choice():
    doctor_id = request.args.get("doctor_id", type=int)
    service_id = request.args.get("service_id", type=int)
    if not all(v and 0 < v < 2**31 for v in (doctor_id, service_id)):
        raise FormError("Выберите врача и услугу.")
    _, service = booking.validate_choice(doctor_id, service_id)
    return doctor_id, service


@bp.get("/calendar")
@role_required("client")
def month_availability():
    try:
        doctor_id, service = choice()
        year, month = map(int, request.args.get("month", "").split("-"))
        if not 2000 <= year <= 2100:
            raise ValueError
        first = date(year, month, 1)
        last = date(year, month, calendar.monthrange(year, month)[1])
    except FormError as error:
        return jsonify(error=str(error)), 400
    except ValueError:
        return jsonify(error="Некорректный месяц."), 400
    slots = booking.free_slots_range(doctor_id, service, first, last)
    return jsonify(days={day.isoformat(): len(items) for day, items in slots.items()})


@bp.get("/slots")
@role_required("client")
def day_slots():
    try:
        doctor_id, service = choice()
        day = date.fromisoformat(request.args.get("date", ""))
    except FormError as error:
        return jsonify(error=str(error)), 400
    except ValueError:
        return jsonify(error="Некорректная дата."), 400
    slots = booking.free_slots_range(doctor_id, service, day, day).get(day, [])
    return jsonify(slots=[s.strftime("%H:%M") for s in slots])
