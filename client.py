from decimal import Decimal, InvalidOperation

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from ..database import appointments, doctors, pets, services
from ..security import role_required
from ..services import booking
from ..utils import SEXES, SPECIES, FormError, clinic_now, text_field

bp = Blueprint("client", __name__)


def pet_data(form):
    species, sex = form.get("species"), form.get("sex")
    if species not in SPECIES:
        raise FormError("Выберите вид животного.")
    if sex not in SEXES:
        raise FormError("Укажите пол питомца.")
    try:
        age = Decimal((form.get("age_years") or "").strip().replace(",", "."))
        if not age.is_finite() or not 0 <= age <= 100:
            raise FormError("Возраст: число от 0 до 100.")
    except InvalidOperation:
        raise FormError("Введите возраст числом, например 2 или 0,5.") from None
    return {"name": text_field(form, "name", "Имя питомца", 60), "species": species, "sex": sex,
            "breed": text_field(form, "breed", "Порода", 80, required=False),
            "age_years": age.quantize(Decimal("0.1"))}


@bp.get("/cabinet")
@role_required("client")
def dashboard():
    mine = appointments.find(client_id=g.user["id"])
    now = clinic_now()
    upcoming = [a for a in mine if a["status"] in appointments.ACTIVE and a["ends_at"] >= now]
    past = [a for a in reversed(mine) if a not in upcoming]
    return render_template("client/dashboard.html", pets=pets.for_owner(g.user["id"]),
                           upcoming=upcoming, past=past, transitions=booking.allowed_transitions,
                           visits=sum(a["status"] == "completed" for a in mine))


@bp.route("/cabinet/pets/new", methods=["GET", "POST"])
@bp.route("/cabinet/pets/<int:pet_id>/edit", methods=["GET", "POST"])
@role_required("client")
def pet_form(pet_id=None):
    pet = None
    if pet_id:
        pet = pets.get_owned(pet_id, g.user["id"]) or abort(404)
    next_booking = request.values.get("from") == "booking"
    if request.method == "POST":
        try:
            data = pet_data(request.form)
            if pet:
                pets.update(pet_id, g.user["id"], data)
                flash("Данные питомца сохранены.", "success")
            else:
                new_id = pets.create(g.user["id"], data)
                flash(f"Питомец {data['name']} добавлен.", "success")
                if next_booking:
                    return redirect(url_for("client.book", pet=new_id))
            return redirect(url_for("client.dashboard"))
        except FormError as error:
            flash(str(error), "error")
    values = request.form if request.method == "POST" else (pet or {})
    return render_template("client/pet_form.html", pet=pet, values=values, next_booking=next_booking)


@bp.post("/cabinet/pets/<int:pet_id>/delete")
@role_required("client")
def pet_delete(pet_id):
    if not pets.get_owned(pet_id, g.user["id"]):
        abort(404)
    if appointments.find(pet_id=pet_id, statuses=appointments.ACTIVE):
        flash("Сначала отмените или завершите активные записи этого питомца.", "error")
    else:
        pets.remove(pet_id)
        flash("Питомец удалён из списка. История посещений сохранена.", "success")
    return redirect(url_for("client.dashboard"))


@bp.route("/booking", methods=["GET", "POST"])
@role_required("client")
def book():
    if request.method == "POST":
        form = request.form
        try:
            try:
                ids = [int(form.get(k) or "") for k in ("pet_id", "doctor_id", "service_id")]
            except ValueError:
                raise FormError("Выберите питомца, услугу и врача.") from None
            booking.book(g.user["id"], *ids, form.get("date"), form.get("time"),
                         text_field(form, "comment", "Комментарий", 500, required=False))
            flash("Заявка отправлена. Врач подтвердит запись — статус виден в кабинете.", "success")
            return redirect(url_for("client.dashboard"))
        except FormError as error:
            flash(str(error), "error")
    doctor_list = [dict(d, service_ids=sorted(doctors.service_ids(d["id"]))) for d in doctors.all_doctors()]
    selected = {
        "pet": request.values.get("pet_id") or request.args.get("pet", ""),
        "service": request.values.get("service_id") or request.args.get("service", ""),
        "doctor": request.values.get("doctor_id") or request.args.get("doctor", ""),
        "comment": request.form.get("comment", ""),
    }
    return render_template("client/booking.html", pets=pets.for_owner(g.user["id"]),
                           services=services.all_services(), doctors=doctor_list, selected=selected,
                           today=clinic_now().date(), last_day=booking.last_bookable_day())


@bp.post("/cabinet/appointments/<int:appointment_id>/cancel")
@role_required("client")
def cancel(appointment_id):
    appointment = appointments.get(appointment_id)
    if not appointment or appointment["client_id"] != g.user["id"]:
        abort(404)
    try:
        booking.apply_status(appointment, "cancelled", "client", "Отменено клиентом")
        flash("Запись отменена, время снова свободно.", "success")
    except FormError as error:
        flash(str(error), "error")
    return redirect(url_for("client.dashboard"))


@bp.get("/history")
@role_required("client")
def history():
    mine = appointments.find(client_id=g.user["id"], status="completed", newest_first=True)
    # Список питомцев берём из истории, чтобы фильтр включал и архивных.
    choices = {a["pet_id"]: a["pet_name"] for a in mine}
    selected = request.args.get("pet", type=int)
    if selected:
        mine = [a for a in mine if a["pet_id"] == selected]
    return render_template("client/history.html", visits=mine, choices=choices, selected=selected)
