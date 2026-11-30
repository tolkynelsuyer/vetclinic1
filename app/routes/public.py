from pathlib import Path

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for

from ..database import doctors, messages, services
from ..security import RateLimiter
from ..utils import FormError, text_field

bp = Blueprint("public", __name__)
contact_limiter = RateLimiter(limit=5, window=600)


def hero_photo():
    """Своё фото на главной: положите hero.jpg/png/webp в static/img/photos/."""
    for ext in ("jpg", "jpeg", "png", "webp"):
        if Path(current_app.static_folder, "img", "photos", f"hero.{ext}").exists():
            return f"img/photos/hero.{ext}"
    return None


@bp.get("/")
def index():
    return render_template("public/index.html", services=services.all_services(),
                           doctors=doctors.all_doctors()[:4], photo=hero_photo())


@bp.get("/services")
def service_list():
    items = services.all_services()
    categories = sorted({s["category"] for s in items})
    return render_template("public/services.html", services=items, categories=categories)


@bp.get("/team")
def team():
    all_services = {s["id"]: s for s in services.all_services()}
    team_list = [dict(d, services=[all_services[i]["name"] for i in sorted(doctors.service_ids(d["id"]))
                                   if i in all_services]) for d in doctors.all_doctors()]
    return render_template("public/team.html", doctors=team_list)


@bp.route("/contacts", methods=["GET", "POST"])
def contacts():
    if request.method == "POST":
        try:
            if contact_limiter.blocked(request.remote_addr):
                raise FormError("Слишком много сообщений. Попробуйте через 10 минут.")
            messages.create(text_field(request.form, "name", "Имя"),
                            text_field(request.form, "contact", "Телефон или email", 160, min_length=5),
                            text_field(request.form, "body", "Сообщение", 2000, min_length=5))
            contact_limiter.hit(request.remote_addr)
            flash("Спасибо! Сообщение отправлено администратору клиники.", "success")
            return redirect(url_for("public.contacts"))
        except FormError as error:
            flash(str(error), "error")
    return render_template("public/contacts.html")
