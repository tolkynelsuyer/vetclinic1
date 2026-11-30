"""Подключение к PostgreSQL: одно соединение на один запрос Flask."""
from pathlib import Path

import psycopg
from flask import current_app, g
from psycopg.rows import dict_row

SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def get_db():
    if "db" not in g:
        g.db = psycopg.connect(current_app.config["DATABASE_URL"],
                               row_factory=dict_row, autocommit=True)
    return g.db


def query(sql, params=None):
    return get_db().execute(sql, params).fetchall()


def query_one(sql, params=None):
    return get_db().execute(sql, params).fetchone()


def execute(sql, params=None):
    """Выполнить изменяющий запрос и вернуть число затронутых строк."""
    return get_db().execute(sql, params).rowcount


def transaction():
    return get_db().transaction()


def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def create_schema(reset=False):
    if reset:
        get_db().execute(
            "DROP TABLE IF EXISTS messages, visit_records, appointments, days_off, schedules, "
            "doctor_services, pets, services, doctors, users CASCADE")
    get_db().execute(SCHEMA_PATH.read_text(encoding="utf-8"))


def init_app(app):
    app.teardown_appcontext(close_db)
