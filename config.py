import os
import secrets
from datetime import timedelta

from dotenv import load_dotenv

load_dotenv()


class Config:
    DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://vetclinic:vetclinic@localhost:5432/vetclinic")
    # Без SECRET_KEY в .env создаётся временный ключ: после перезапуска придётся войти заново.
    SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_hex(32)
    CLINIC_TIMEZONE = os.getenv("CLINIC_TIMEZONE", "Asia/Almaty")
    DEMO_MODE = os.getenv("DEMO_MODE", "0") == "1"

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv("COOKIE_SECURE", "0") == "1"
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)
    MAX_CONTENT_LENGTH = 1024 * 1024

    SLOT_STEP_MINUTES = 30
    BOOKING_LEAD_MINUTES = 60
    BOOKING_HORIZON_DAYS = 60

    CLINIC = {
        "name": "VetClinic",
        "phone": "+7 (700) 000-00-00",
        "email": "hello@vetclinic.example",
        "address": "г. Алматы, ул. Примерная, 1 (демо-адрес)",
        "hours": [("Понедельник — пятница", "09:00 — 19:00"),
                  ("Суббота", "10:00 — 16:00"),
                  ("Воскресенье", "выходной")],
    }
