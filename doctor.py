from datetime import date, datetime, timedelta

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from ..database import appointments, doctors, pets
from ..security import role_required
from ..services import booking
from ..utils import FormError, clinic_now, text_field

bp = Blueprint("doctor", __name__, url_prefix="/doctor")


def current_doctor():
    return doctors.get_by_user(g.user["id"]) or abort(403)


def own_appointment(appointment_id):
    appointment = appointments.get(appointment_id)
    if not appointment or appointment["doctor_id"] != current_doctor()["id"]:
        abort(404)
    return appointment


@bp.get("/")
@role_required("doctor")
def dashboard():
    doctor, now = current_doctor(), clinic_now()
    midnight = datetime.combine(now.date(), datetime.min.time())
    today = appointments.find(doctor_id=doctor["id"], date_from=midnight,
                              date_to=midnight + timedelta(days=1),
                              statuses=("pending", "confirmed", "completed", "no_show"))
    pending = appointments.find(doctor_id=doctor["id"], status="pending")
    upcoming = appointments.find(doctor_id=doctor["id"], status="confirmed", date_from=now)
    # Подтверждённые приёмы, время которых прошло, но итог не отмечен.
    unfinished = appointments.find(doctor_id=doctor["id"], status="confirmed", date_to=now)
    return render_template("doctor/dashboard.html", doctor=doctor, today=today, pending=pending,
                           upcoming=upcoming, unfinished=unfinished, now=now,
                           transitions=booking.allowed_transitions)


@bp.get("/schedule")
@role_required("doctor")
def schedule():
    doctor, today = current_doctor(), clinic_now().date()
    try:
        anchor = date.fromisoformat(request.args.get("week", ""))
        if not 2000 <= anchor.year <= 2100:
            anchor = today
    except ValueError:
        anchor = today
    monday = anchor - timedelta(days=anchor.weekday())
    start = datetime.combine(monday, datetime.min.time())
    items = appointments.find(doctor_id=doctor["id"], date_from=start,
                              date_to=start + timedelta(days=7),
                              statuses=("pending", "confirmed", "completed", "no_show"))
    hours = doctors.schedule(doctor["id"])
    off = {r["day"]: r["reason"] for r in doctors.days_off(doctor["id"], monday)}
    week = [{"date": monday + timedelta(days=i), "hours": hours.get(i),
             "off": off.get(monday + timedelta(days=i)),
             "is_off": monday + timedelta(days=i) in off,
             "items": [a for a in items if a["starts_at"].date() == monday + timedelta(days=i)]}
            for i in range(7)]
    return render_template("doctor/schedule.html", week=week, today=today,
                           previous=monday - timedelta(days=7), following=monday + timedelta(days=7))


@bp.route("/appointments/<int:appointment_id>", methods=["GET", "POST"])
@role_required("doctor")
def appointment(appointment_id):
    item = own_appointment(appointment_id)
    can_record = item["status"] in ("confirmed", "completed") and item["starts_at"] <= clinic_now()
    if request.method == "POST":
        if not can_record:
            abort(403)
        try:
            appointments.save_record(
                appointment_id,
                text_field(request.form, "diagnosis", "Диагноз", 3000),
                text_field(request.form, "comments", "Комментарии", 3000, required=False),
                text_field(request.form, "recommendations", "Рекомендации", 3000, required=False))
            if request.form.get("action") == "complete" and item["status"] == "confirmed":
                booking.apply_status(appointments.get(appointment_id), "completed", "doctor")
                flash("Приём завершён. Клиент видит заключение в истории посещений.", "success")
            else:
                flash("Заключение сохранено.", "success")
            return redirect(url_for("doctor.appointment", appointment_id=appointment_id))
        except FormError as error:
            flash(str(error), "error")
    history = [a for a in appointments.find(pet_id=item["pet_id"], status="completed", newest_first=True)
               if a["id"] != appointment_id]
    # Отменённая или отклонённая заявка не открывает доступ к медкарте.
    if not pets.get_for_doctor(item["pet_id"], item["doctor_id"]):
        history = None
    return render_template("doctor/appointment.html", item=item, history=history, can_record=can_record,
                           options=booking.allowed_transitions(item, "doctor"))


@bp.post("/appointments/<int:appointment_id>/status")
@role_required("doctor")
def set_status(appointment_id):
    item = own_appointment(appointment_id)
    try:
        note = text_field(request.form, "note", "Причина", 300, required=False)
        booking.apply_status(item, request.form.get("status"), "doctor", note)
        flash("Статус приёма обновлён.", "success")
    except FormError as error:
        flash(str(error), "error")
    if request.form.get("back") == "dashboard":
        return redirect(url_for("doctor.dashboard"))
    return redirect(url_for("doctor.appointment", appointment_id=appointment_id))


@bp.get("/patients")
@role_required("doctor")
def patients():
    text = request.args.get("q", "").strip()[:80].replace("\x00", "")
    return render_template("doctor/patients.html", q=text,
                           patients=pets.patients_of(current_doctor()["id"], text))


@bp.get("/pets/<int:pet_id>")
@role_required("doctor")
def pet_history(pet_id):
    pet = pets.get_for_doctor(pet_id, current_doctor()["id"]) or abort(404)
    visits = appointments.find(pet_id=pet_id, status="completed", newest_first=True)
    return render_template("doctor/pet.html", pet=pet, visits=visits)
