from datetime import date, datetime, time, timedelta

import psycopg
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from werkzeug.security import generate_password_hash

from ..database import appointments, doctors, messages, services, stats, users
from ..database.connection import transaction
from ..security import login_user, role_required
from ..services import booking
from ..services.icons import PATHS
from ..utils import (ROLES, STATUSES, WEEKDAYS, FormError, clinic_now, email_field, int_field,
                     password_field, phone_field, text_field)

bp = Blueprint("admin", __name__, url_prefix="/admin")
SERVICE_ICONS = {
    "stethoscope": "Стетоскоп", "clipboard": "Планшет", "syringe": "Шприц", "chip": "Чип",
    "pulse": "Пульс", "drop": "Капля", "tooth": "Зуб", "scissors": "Ножницы",
    "sparkle": "Уход", "heart": "Сердце", "paw": "Лапа",
}
assert set(SERVICE_ICONS) <= set(PATHS)


@bp.get("/")
@role_required("admin")
def dashboard():
    midnight = datetime.combine(clinic_now().date(), datetime.min.time())
    return render_template(
        "admin/dashboard.html", stats=stats.overview(midnight, midnight + timedelta(days=1)),
        recent=appointments.find(statuses=appointments.ACTIVE, date_from=clinic_now(), limit=8))


@bp.get("/statistics")
@role_required("admin")
def statistics():
    today = clinic_now().date()
    first = today - timedelta(days=today.weekday() + 21)
    last = first + timedelta(days=35)
    rows = {r["day"]: r for r in stats.by_day(first, last)}
    days = [{"day": first + timedelta(days=i),
             "total": rows.get(first + timedelta(days=i), {}).get("total", 0)} for i in range(35)]
    midnight = datetime.combine(today, datetime.min.time())
    return render_template(
        "admin/statistics.html", days=days, today=today,
        overview=stats.overview(midnight, midnight + timedelta(days=1)),
        by_status=stats.by_status(), by_doctor=stats.by_doctor(), popular=stats.popular_services())


# ---------- Врачи ----------

@bp.get("/doctors")
@role_required("admin")
def doctor_list():
    return render_template("admin/doctors.html", doctors=doctors.all_doctors(active_only=False))


@bp.route("/doctors/new", methods=["GET", "POST"])
@bp.route("/doctors/<int:doctor_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def doctor_form(doctor_id=None):
    doctor = (doctors.get(doctor_id) or abort(404)) if doctor_id else None
    selected = doctors.service_ids(doctor_id) if doctor else set()
    if request.method == "POST":
        form = request.form
        selected = {int(v) for v in form.getlist("services") if v.isdecimal() and len(v) < 9}
        try:
            name = text_field(form, "full_name", "Имя и фамилия", min_length=2)
            email = email_field(form)
            phone = phone_field(form, required=False)
            specialization = text_field(form, "specialization", "Специализация")
            years = int_field(form, "experience_years", "Стаж, лет", 0, 70)
            bio = text_field(form, "bio", "О враче", 1000, required=False)
            password = password_field(form) if (not doctor or form.get("password")) else None
            other = users.get_by_email(email)
            if other and (not doctor or other["id"] != doctor["user_id"]):
                raise FormError("Этот email уже используется.")
            try:
                with transaction():
                    if doctor:
                        users.update_profile(doctor["user_id"], email, name, phone)
                        if password:
                            users.set_password(doctor["user_id"], generate_password_hash(password))
                        doctors.update(doctor_id, specialization, years, bio)
                        target = doctor_id
                    else:
                        user_id = users.create(email, generate_password_hash(password), name, phone, "doctor")
                        target = doctors.create(user_id, specialization, years, bio)
                    doctors.set_services(target, selected)
            except psycopg.errors.UniqueViolation:
                raise FormError("Этот email уже используется.") from None
            if doctor:
                flash("Данные врача сохранены.", "success")
                return redirect(url_for("admin.doctor_list"))
            flash("Аккаунт врача создан. Теперь настройте расписание.", "success")
            return redirect(url_for("admin.schedule", doctor=target))
        except FormError as error:
            flash(str(error), "error")
    values = request.form if request.method == "POST" else (doctor or {})
    return render_template("admin/doctor_form.html", doctor=doctor, values=values, selected=selected,
                           services=services.all_services(active_only=False))


@bp.post("/doctors/<int:doctor_id>/delete")
@role_required("admin")
def doctor_delete(doctor_id):
    doctor = doctors.get(doctor_id) or abort(404)
    if appointments.find(doctor_id=doctor_id, statuses=appointments.ACTIVE, limit=1):
        flash("У врача есть незакрытые записи. Сначала отмените или завершите их.", "error")
    elif appointments.find(doctor_id=doctor_id, limit=1):
        users.set_active(doctor["user_id"], False)
        flash("У врача есть история приёмов, поэтому аккаунт отключён, а история сохранена.", "info")
    else:
        users.delete(doctor["user_id"])
        flash("Врач удалён.", "success")
    return redirect(url_for("admin.doctor_list"))


# ---------- Услуги ----------

@bp.get("/services")
@role_required("admin")
def service_list():
    return render_template("admin/services.html", services=services.all_services(active_only=False))


@bp.route("/services/new", methods=["GET", "POST"])
@bp.route("/services/<int:service_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def service_form(service_id=None):
    service = (services.get(service_id) or abort(404)) if service_id else None
    selected = {d["id"] for d in doctors.all_doctors(active_only=False)
                if service_id in doctors.service_ids(d["id"])} if service else set()
    if request.method == "POST":
        form = request.form
        selected = {int(v) for v in form.getlist("doctors") if v.isdecimal() and len(v) < 9}
        try:
            data = {"name": text_field(form, "name", "Название"),
                    "category": text_field(form, "category", "Категория", 60),
                    "description": text_field(form, "description", "Описание", 600, required=False),
                    "price": int_field(form, "price", "Цена", 0, 10_000_000),
                    "duration_min": int_field(form, "duration_min", "Длительность", 10, 480),
                    "icon": form.get("icon") if form.get("icon") in SERVICE_ICONS else "paw"}
            try:
                with transaction():
                    if service:
                        services.update(service_id, data)
                        target = service_id
                    else:
                        target = services.create(data)
                    for doctor in doctors.all_doctors(active_only=False):
                        ids = doctors.service_ids(doctor["id"])
                        ids = ids | {target} if doctor["id"] in selected else ids - {target}
                        doctors.set_services(doctor["id"], ids)
            except psycopg.errors.UniqueViolation:
                raise FormError("Услуга с таким названием уже есть.") from None
            flash("Услуга сохранена.", "success")
            return redirect(url_for("admin.service_list"))
        except FormError as error:
            flash(str(error), "error")
    values = request.form if request.method == "POST" else (service or {})
    return render_template("admin/service_form.html", service=service, values=values,
                           icons=SERVICE_ICONS, selected=selected,
                           doctors=doctors.all_doctors(active_only=False))


@bp.post("/services/<int:service_id>/<action>")
@role_required("admin")
def service_action(service_id, action):
    services.get(service_id) or abort(404)
    if action == "delete":
        if services.delete_or_hide(service_id):
            flash("Услуга удалена.", "success")
        else:
            flash("Услуга использовалась в приёмах, поэтому скрыта, а не удалена.", "info")
    elif action in ("show", "hide"):
        services.set_active(service_id, action == "show")
        flash("Видимость услуги изменена.", "success")
    else:
        abort(404)
    return redirect(url_for("admin.service_list"))


# ---------- Расписание ----------

def parse_schedule(form):
    def parse(value):
        try:
            return datetime.strptime(value or "", "%H:%M").time()
        except ValueError:
            raise FormError("Заполните время начала и конца для всех рабочих дней.") from None

    days = []
    for weekday in range(7):
        if not form.get(f"work_{weekday}"):
            continue
        label = WEEKDAYS[weekday]
        start, end = parse(form.get(f"start_{weekday}")), parse(form.get(f"end_{weekday}"))
        if start >= end:
            raise FormError(f"{label}: начало должно быть раньше конца.")
        raw_start, raw_end = form.get(f"break_start_{weekday}"), form.get(f"break_end_{weekday}")
        break_start = break_end = None
        if raw_start or raw_end:
            break_start, break_end = parse(raw_start), parse(raw_end)
            if not start <= break_start < break_end <= end:
                raise FormError(f"{label}: перерыв должен быть внутри рабочего дня.")
        days.append({"weekday": weekday, "start": start, "end": end,
                     "break_start": break_start, "break_end": break_end})
    return days


def outside_schedule(doctor_id):
    """Активные будущие записи, не попадающие в текущее расписание врача."""
    hours = doctors.schedule(doctor_id)
    off = {r["day"] for r in doctors.days_off(doctor_id, clinic_now().date())}
    result = []
    for item in appointments.future_active(doctor_id, clinic_now()):
        day, begin, end = item["starts_at"].date(), item["starts_at"].time(), item["ends_at"].time()
        rule = hours.get(day.weekday())
        if (day in off or rule is None or begin < rule["start_time"] or end > rule["end_time"]
                or (rule["break_start"] and begin < rule["break_end"] and end > rule["break_start"])):
            result.append(item)
    return result


@bp.route("/schedule", methods=["GET", "POST"])
@role_required("admin")
def schedule():
    doctor_list = doctors.all_doctors(active_only=False)
    doctor_id = request.values.get("doctor", type=int) or (doctor_list[0]["id"] if doctor_list else None)
    doctor = (doctors.get(doctor_id) or abort(404)) if doctor_id else None
    if request.method == "POST" and doctor:
        action = request.form.get("action")
        try:
            if action == "week":
                days = parse_schedule(request.form)
                with transaction():
                    doctors.save_schedule(doctor_id, days)
                flash("Расписание сохранено.", "success")
            elif action == "add_off":
                try:
                    day = date.fromisoformat(request.form.get("day", ""))
                except ValueError:
                    raise FormError("Выберите дату выходного.") from None
                if day < clinic_now().date():
                    raise FormError("Нельзя добавить выходной в прошлом.")
                doctors.add_day_off(doctor_id, day,
                                    text_field(request.form, "reason", "Причина", 160, required=False))
                flash("Выходной добавлен.", "success")
            elif action == "remove_off":
                doctors.remove_day_off(request.form.get("day_off_id", type=int) or 0, doctor_id)
                flash("Выходной удалён.", "success")
            return redirect(url_for("admin.schedule", doctor=doctor_id))
        except FormError as error:
            flash(str(error), "error")
    return render_template(
        "admin/schedule.html", doctors=doctor_list, doctor=doctor, today=clinic_now().date(),
        hours=doctors.schedule(doctor_id) if doctor else {},
        days_off=doctors.days_off(doctor_id, clinic_now().date()) if doctor else [],
        conflicts=outside_schedule(doctor_id) if doctor else [])


# ---------- Записи ----------

@bp.get("/appointments")
@role_required("admin")
def appointment_list():
    status = request.args.get("status") if request.args.get("status") in STATUSES else ""
    doctor_id = request.args.get("doctor", type=int)
    if doctor_id and not 0 < doctor_id < 2**31:
        doctor_id = None
    text = request.args.get("q", "").strip()[:80].replace("\x00", "")
    try:
        day = date.fromisoformat(request.args.get("date", ""))
        if not 2000 <= day.year <= 2100:
            day = None
    except ValueError:
        day = None
    start = datetime.combine(day, time()) if day else None
    items = appointments.find(status=status, doctor_id=doctor_id, text=text, date_from=start,
                              date_to=start + timedelta(days=1) if start else None,
                              newest_first=True, limit=300)
    return render_template("admin/appointments.html", items=items, status=status, day=day, q=text,
                           doctor_id=doctor_id, doctors=doctors.all_doctors(active_only=False),
                           transitions=booking.allowed_transitions)


@bp.post("/appointments/<int:appointment_id>/status")
@role_required("admin")
def set_status(appointment_id):
    item = appointments.get(appointment_id) or abort(404)
    try:
        booking.apply_status(item, request.form.get("status"), "admin", "Изменено администратором")
        flash("Статус записи обновлён.", "success")
    except FormError as error:
        flash(str(error), "error")
    return redirect(url_for("admin.appointment_list"))


# ---------- Пользователи ----------

@bp.get("/users")
@role_required("admin")
def user_list():
    role = request.args.get("role") if request.args.get("role") in ROLES else ""
    text = request.args.get("q", "").strip()[:80].replace("\x00", "")
    return render_template("admin/users.html", users=users.search(role, text), role=role, q=text)


@bp.route("/users/<int:user_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def user_form(user_id):
    user = users.get_by_id(user_id) or abort(404)
    if request.method == "POST":
        try:
            name = text_field(request.form, "full_name", "Имя и фамилия", min_length=2)
            email = email_field(request.form)
            phone = phone_field(request.form, required=False)
            password = password_field(request.form) if request.form.get("password") else None
            other = users.get_by_email(email)
            if other and other["id"] != user_id:
                raise FormError("Этот email уже используется.")
            users.update_profile(user_id, email, name, phone)
            if password:
                users.set_password(user_id, generate_password_hash(password))
                if user_id == g.user["id"]:
                    login_user(users.get_by_id(user_id))
            flash("Пользователь сохранён.", "success")
            return redirect(url_for("admin.user_list"))
        except FormError as error:
            flash(str(error), "error")
    values = request.form if request.method == "POST" else user
    return render_template("admin/user_form.html", user=user, values=values)


@bp.post("/users/<int:user_id>/<action>")
@role_required("admin")
def user_action(user_id, action):
    user = users.get_by_id(user_id) or abort(404)
    if user_id == g.user["id"]:
        flash("Нельзя заблокировать или удалить собственный аккаунт.", "error")
    elif action in ("block", "unblock"):
        users.set_active(user_id, action == "unblock")
        flash("Доступ пользователя изменён.", "success")
    elif action == "delete":
        if user["role"] == "doctor":
            flash("Врачей удаляйте в разделе «Врачи».", "error")
        else:
            try:
                users.delete(user_id)
                flash("Пользователь удалён.", "success")
            except (psycopg.errors.ForeignKeyViolation, psycopg.errors.RestrictViolation):
                flash("У клиента есть история записей. Его можно только заблокировать.", "error")
    else:
        abort(404)
    return redirect(url_for("admin.user_list"))


# ---------- Сообщения с сайта ----------

@bp.get("/messages")
@role_required("admin")
def message_list():
    return render_template("admin/messages.html", messages=messages.all_messages())


@bp.post("/messages/<int:message_id>/<action>")
@role_required("admin")
def message_action(message_id, action):
    if action == "read":
        messages.mark_read(message_id)
    elif action == "delete":
        messages.delete(message_id)
    else:
        abort(404)
    return redirect(url_for("admin.message_list"))
