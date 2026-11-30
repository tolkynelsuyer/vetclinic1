import psycopg
from flask import Blueprint, current_app, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from ..database import users
from ..database.seed import PASSWORDS
from ..security import HOME, RateLimiter, login_user, role_required, safe_next
from ..utils import FormError, email_field, password_field, phone_field, text_field

bp = Blueprint("auth", __name__)
login_limiter = RateLimiter(limit=7, window=300)
# Сравниваем с фиктивным хешем, чтобы по времени ответа нельзя было узнать, есть ли email.
DUMMY_HASH = generate_password_hash("not-a-real-password")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for(HOME[g.user["role"]]))
    next_url = safe_next(request.values.get("next"))
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower().replace("\x00", "")
        key = (request.remote_addr, email)
        if login_limiter.blocked(key):
            flash("Слишком много попыток входа. Подождите 5 минут.", "error")
        else:
            user = users.get_by_email(email)
            valid = check_password_hash(user["password_hash"] if user else DUMMY_HASH,
                                        request.form.get("password") or "")
            if user and valid and user["is_active"]:
                login_limiter.reset(key)
                login_user(user)
                flash(f"Здравствуйте, {user['full_name']}!", "success")
                return redirect(next_url or url_for(HOME[user["role"]]))
            login_limiter.hit(key)
            flash("Неверный email или пароль, либо аккаунт заблокирован.", "error")
    demo = None
    if current_app.config["DEMO_MODE"]:
        demo = [("Клиент", "client@vetclinic.example", PASSWORDS["client"]),
                ("Доктор", "doctor@vetclinic.example", PASSWORDS["doctor"]),
                ("Администратор", "admin@vetclinic.example", PASSWORDS["admin"])]
    return render_template("auth/login.html", next_url=next_url, demo=demo)


@bp.route("/register", methods=["GET", "POST"])
def register():
    """Самостоятельная регистрация — только для клиентов: роль задаётся на сервере."""
    if g.user:
        return redirect(url_for(HOME[g.user["role"]]))
    next_url = safe_next(request.values.get("next"))
    if request.method == "POST":
        try:
            name = text_field(request.form, "full_name", "Имя и фамилия", min_length=2)
            email = email_field(request.form)
            phone = phone_field(request.form)
            password = password_field(request.form)
            if password != request.form.get("password_confirm"):
                raise FormError("Пароли не совпадают.")
            if users.get_by_email(email):
                raise FormError("Аккаунт с таким email уже есть.")
            try:
                user_id = users.create(email, generate_password_hash(password), name, phone, "client")
            except psycopg.errors.UniqueViolation:
                raise FormError("Аккаунт с таким email уже есть.") from None
            login_user(users.get_by_id(user_id))
            flash("Аккаунт создан. Добавьте питомца, чтобы записаться на приём.", "success")
            return redirect(next_url or url_for("client.dashboard"))
        except FormError as error:
            flash(str(error), "error")
    return render_template("auth/register.html", next_url=next_url)


@bp.post("/logout")
def logout():
    session.clear()
    flash("Вы вышли из аккаунта.", "info")
    return redirect(url_for("public.index"))


@bp.route("/profile", methods=["GET", "POST"])
@role_required("client", "doctor", "admin")
def profile():
    if request.method == "POST":
        try:
            if request.form.get("action") == "password":
                if not check_password_hash(g.user["password_hash"],
                                           request.form.get("current_password") or ""):
                    raise FormError("Текущий пароль указан неверно.")
                users.set_password(g.user["id"], generate_password_hash(password_field(request.form)))
                login_user(users.get_by_id(g.user["id"]))
                flash("Пароль изменён.", "success")
            else:
                name = text_field(request.form, "full_name", "Имя и фамилия", min_length=2)
                phone = phone_field(request.form, required=g.user["role"] == "client")
                users.update_profile(g.user["id"], g.user["email"], name, phone)
                flash("Профиль сохранён.", "success")
            return redirect(url_for("auth.profile"))
        except FormError as error:
            flash(str(error), "error")
    return render_template("auth/profile.html")
