"""Сессии, CSRF-защита, роли и заголовки безопасности."""
import hashlib
import hmac
import secrets
import time
from functools import wraps
from urllib.parse import urlsplit

from flask import abort, flash, g, redirect, request, session, url_for

from .database import users

HOME = {"client": "client.dashboard", "doctor": "doctor.dashboard", "admin": "admin.dashboard"}


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def password_stamp(user):
    """После смены пароля все прежние сессии становятся недействительными."""
    return hashlib.sha256(user["password_hash"].encode()).hexdigest()[:16]


def login_user(user):
    session.clear()
    session.permanent = True
    session["user_id"] = user["id"]
    session["stamp"] = password_stamp(user)


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                flash("Войдите в аккаунт, чтобы продолжить.", "info")
                target = request.full_path.rstrip("?") if request.method == "GET" else None
                return redirect(url_for("auth.login", next=target))
            if g.user["role"] not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


def safe_next(target):
    """Разрешаем перенаправление только на пути этого же сайта."""
    if not target or not target.startswith("/") or target.startswith("//") or "\\" in target:
        return None
    if any(ord(ch) < 32 for ch in target):
        return None
    parts = urlsplit(target)
    return None if parts.scheme or parts.netloc else target


class RateLimiter:
    """Простое ограничение попыток в памяти одного процесса."""

    def __init__(self, limit, window):
        self.limit, self.window, self.hits = limit, window, {}

    def _recent(self, key):
        edge = time.monotonic() - self.window
        self.hits[key] = [t for t in self.hits.get(key, []) if t > edge]
        return self.hits[key]

    def blocked(self, key):
        return len(self._recent(key)) >= self.limit

    def hit(self, key):
        self._recent(key).append(time.monotonic())

    def reset(self, key):
        self.hits.pop(key, None)


def init_app(app):
    @app.before_request
    def load_user_and_check_csrf():
        g.user = None
        if request.endpoint == "static":
            return
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token") or ""
            if not hmac.compare_digest(sent.encode(), session.get("csrf", "").encode()) or not sent:
                abort(400, "Сессия формы устарела. Обновите страницу и отправьте форму ещё раз.")
        if "user_id" in session:
            user = users.get_by_id(session["user_id"])
            if user and user["is_active"] and session.get("stamp") == password_stamp(user):
                g.user = user
            else:
                session.clear()

    @app.after_request
    def security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' https://fonts.googleapis.com; "
            "style-src-attr 'unsafe-inline'; font-src 'self' https://fonts.gstatic.com; "
            "img-src 'self' data:; script-src 'self'; frame-ancestors 'none'; "
            "base-uri 'self'; form-action 'self'")
        if g.get("user"):
            response.headers["Cache-Control"] = "no-store"
        return response

    app.jinja_env.globals.update(csrf_token=csrf_token, HOME=HOME)
