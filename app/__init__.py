from flask import Flask, render_template

from config import Config

from . import cli, security, utils
from .database import connection
from .routes import admin, api, auth, client, doctor, public


def create_app(overrides=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    app.config.update(overrides or {})

    connection.init_app(app)
    security.init_app(app)
    utils.init_app(app)
    cli.init_app(app)

    for module in (public, auth, client, doctor, admin, api):
        app.register_blueprint(module.bp)

    errors = {
        400: ("Некорректный запрос", "Обновите страницу и попробуйте ещё раз."),
        403: ("Доступ запрещён", "У вашей учётной записи нет прав для этой страницы."),
        404: ("Страница не найдена", "Возможно, она была удалена или адрес введён с ошибкой."),
        413: ("Слишком большой запрос", "Сократите объём отправляемых данных."),
        500: ("Что-то пошло не так", "Мы не смогли обработать запрос. Попробуйте позже."),
    }

    def make_handler(code):
        def handler(error):
            title, text = errors[code]
            description = getattr(error, "description", "") or ""
            if code == 400 and description.startswith("Сессия"):
                text = description
            return render_template("error.html", code=code, title=title, text=text), code
        return handler

    for code in errors:
        app.register_error_handler(code, make_handler(code))

    return app
