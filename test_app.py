"""Интеграционные тесты на настоящем PostgreSQL.

ВНИМАНИЕ: база из TEST_DATABASE_URL полностью очищается.
    TEST_DATABASE_URL=postgresql://vetclinic:vetclinic@localhost:5432/vetclinic_test pytest
"""
import os
import re
from datetime import datetime, timedelta

import pytest

from app import create_app
from app.database import appointments, doctors, pets, services, users
from app.database.connection import create_schema, execute, query_one
from app.database.seed import seed_demo
from app.routes.auth import login_limiter
from app.routes.public import contact_limiter
from app.services import booking
from app.utils import clinic_now

URL = os.getenv("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="Не задан TEST_DATABASE_URL")


@pytest.fixture()
def app():
    application = create_app({"TESTING": True, "DATABASE_URL": URL, "DEMO_MODE": True})
    with application.app_context():
        create_schema(reset=True)
        seed_demo()
    login_limiter.hits.clear()
    contact_limiter.hits.clear()
    return application


class User:
    def __init__(self, app, email=None, password=None):
        self.client = app.test_client()
        if email:
            response = self.post("/login", email=email, password=password)
            assert response.status_code == 302, "вход не выполнен"

    def get(self, url, **kwargs):
        return self.client.get(url, **kwargs)

    def token(self):
        self.client.get("/contacts")
        with self.client.session_transaction() as session:
            return session["csrf"]

    def post(self, url, follow=False, **data):
        data.setdefault("csrf_token", self.token())
        return self.client.post(url, data=data, follow_redirects=follow)


@pytest.fixture()
def owner(app):
    return User(app, "client@vetclinic.example", "Client123!")


@pytest.fixture()
def vet(app):
    return User(app, "doctor@vetclinic.example", "Doctor123!")


@pytest.fixture()
def admin(app):
    return User(app, "admin@vetclinic.example", "Admin123!")


def one(app, sql, params=None):
    with app.app_context():
        return query_one(sql, params)


def free_slot(app, doctor_id=1, service_id=1):
    with app.app_context():
        today = clinic_now().date()
        slots = booking.free_slots_range(doctor_id, services.get(service_id),
                                         today + timedelta(days=8), today + timedelta(days=20))
        day = min(slots)
        return day.isoformat(), slots[day][0].strftime("%H:%M")


def make_booking(app, owner):
    day, at = free_slot(app)
    response = owner.post("/booking", pet_id=1, doctor_id=1, service_id=1, date=day, time=at, comment="тест")
    assert response.status_code == 302
    return one(app, "SELECT * FROM appointments ORDER BY id DESC LIMIT 1"), day, at


def body(response):
    return response.get_data(as_text=True)


def test_every_page_opens_for_its_role(app, owner, vet, admin):
    for url in ("/", "/services", "/team", "/contacts", "/login", "/register"):
        assert User(app).get(url).status_code == 200, url
    pages = {
        owner: ["/cabinet", "/booking", "/history", "/history?pet=1", "/cabinet/pets/new",
                "/cabinet/pets/1/edit", "/profile"],
        vet: ["/doctor/", "/doctor/schedule", "/doctor/patients", "/doctor/patients?q=%D0%91",
              "/doctor/pets/1", "/doctor/appointments/1", "/doctor/appointments/6", "/profile"],
        admin: ["/admin/", "/admin/statistics", "/admin/doctors", "/admin/doctors/new",
                "/admin/doctors/1/edit", "/admin/services", "/admin/services/new",
                "/admin/services/1/edit", "/admin/schedule", "/admin/appointments",
                "/admin/appointments?status=pending&doctor=1&q=a&date=2026-01-01",
                "/admin/users", "/admin/users?role=client", "/admin/users/5/edit",
                "/admin/messages", "/profile"],
    }
    for user, urls in pages.items():
        for url in urls:
            assert user.get(url).status_code == 200, url


def test_all_internal_links_work(app, owner, vet, admin):
    for user, start in ((User(app), "/"), (owner, "/cabinet"), (vet, "/doctor/"), (admin, "/admin/")):
        queue, seen = [start], set()
        while queue:
            url = queue.pop()
            if url in seen:
                continue
            seen.add(url)
            response = user.get(url, follow_redirects=True)
            assert response.status_code == 200, (start, url)
            if response.mimetype == "text/html":
                queue += [link.replace("&amp;", "&") for link in
                          re.findall(r'(?:href|src)="(/[^"]*)"', body(response))]


def test_roles_are_separated(app, owner, vet, admin):
    guest = User(app)
    for url in ("/cabinet", "/doctor/", "/admin/", "/booking", "/history"):
        response = guest.get(url)
        assert response.status_code == 302 and "/login" in response.location
    for user, urls in ((owner, ["/doctor/", "/admin/", "/doctor/pets/1", "/admin/users"]),
                       (vet, ["/cabinet", "/admin/", "/booking", "/api/slots"]),
                       (admin, ["/cabinet", "/doctor/"])):
        for url in urls:
            assert user.get(url).status_code == 403, url
    assert owner.post("/admin/users/1/delete").status_code == 403


def test_client_sees_only_own_data(app, owner):
    assert owner.get("/cabinet/pets/3/edit").status_code == 404
    assert owner.post("/cabinet/pets/3/delete").status_code == 404
    foreign = one(app, "SELECT id FROM appointments WHERE client_id <> 6 AND status='pending' LIMIT 1")
    assert owner.post(f"/cabinet/appointments/{foreign['id']}/cancel").status_code == 404
    page = body(owner.get("/cabinet")) + body(owner.get("/history?pet=3"))
    assert "Рекс" not in page and "Снежок" not in page
    day, at = free_slot(app)
    owner.post("/booking", pet_id=3, doctor_id=1, service_id=1, date=day, time=at)
    assert one(app, "SELECT count(*) AS n FROM appointments")["n"] == 11


def test_doctor_sees_only_related_data(app, vet):
    foreign = one(app, "SELECT id FROM appointments WHERE doctor_id <> 1 LIMIT 1")["id"]
    assert vet.get(f"/doctor/appointments/{foreign}").status_code == 404
    assert vet.post(f"/doctor/appointments/{foreign}/status", status="rejected").status_code == 404
    with app.app_context():
        user_id = users.create("new@example.com", "x", "Новый Клиент", "", "client")
        pet_id = pets.create(user_id, {"name": "Тайна", "species": "Кошка", "breed": "",
                                       "age_years": 1, "sex": "female"})
    assert vet.get(f"/doctor/pets/{pet_id}").status_code == 404
    assert "Тайна" not in body(vet.get("/doctor/patients"))


def test_registration_creates_only_clients(app):
    guest = User(app)
    guest.post("/register", full_name="Тест Тестов", email="T@Example.com", phone="+7 700 123 45 67",
               password="Secret123", password_confirm="Secret123", role="admin")
    created = one(app, "SELECT * FROM users WHERE email='t@example.com'")
    assert created["role"] == "client" and created["password_hash"] != "Secret123"
    assert "уже есть" in body(User(app).post("/register", full_name="Другой", email="t@example.com",
                              phone="+7 700 123 45 67", password="Secret123", password_confirm="Secret123"))


def test_csrf_redirect_and_login_limit(app):
    assert app.test_client().post("/login", data={"email": "a", "password": "b"}).status_code == 400
    guest = User(app)
    response = guest.post("/login", email="client@vetclinic.example", password="Client123!",
                          next="//evil.example")
    assert response.location == "/cabinet"
    guest = User(app)
    for _ in range(7):
        guest.post("/login", email="admin@vetclinic.example", password="wrong")
    assert "Слишком много" in body(guest.post("/login", email="admin@vetclinic.example", password="Admin123!"))


def test_pets_crud(app, owner):
    data = dict(name="Тоша", species="Кошка", breed="", age_years="0,5", sex="male")
    assert owner.post("/cabinet/pets/new", **data).status_code == 302
    pet = one(app, "SELECT * FROM pets ORDER BY id DESC LIMIT 1")
    assert float(pet["age_years"]) == 0.5
    owner.post(f"/cabinet/pets/{pet['id']}/edit", **dict(data, name="Тихон"))
    assert one(app, "SELECT name FROM pets WHERE id=%s", (pet["id"],))["name"] == "Тихон"
    for bad in ("NaN", "-1", "abc", "1000"):
        assert owner.post("/cabinet/pets/new", **dict(data, age_years=bad)).status_code == 200, bad
    owner.post(f"/cabinet/pets/{pet['id']}/delete")
    assert one(app, "SELECT 1 AS x FROM pets WHERE id=%s", (pet["id"],)) is None


def test_booking_cancel_and_no_double_booking(app, owner):
    item, day, at = make_booking(app, owner)
    assert item["status"] == "pending" and item["price"] == 7000
    url = f"/api/slots?doctor_id=1&service_id=1&date={day}"
    assert at not in owner.get(url).json["slots"]
    assert owner.get(f"/api/calendar?doctor_id=1&service_id=1&month={day[:7]}").json["days"]
    again = owner.post("/booking", pet_id=2, doctor_id=1, service_id=1, date=day, time=at)
    assert "уже недоступно" in body(again)
    # Тот же питомец не может быть в то же время у другого врача.
    clash = owner.post("/booking", pet_id=1, doctor_id=2, service_id=1, date=day, time=at)
    assert "пересекается" in body(clash) or "уже недоступно" in body(clash)
    owner.post(f"/cabinet/appointments/{item['id']}/cancel")
    assert at in owner.get(url).json["slots"]


def test_database_rejects_overlap(app, owner):
    item, _, _ = make_booking(app, owner)
    import psycopg
    with app.app_context(), pytest.raises(psycopg.errors.ExclusionViolation):
        appointments.create(6, 2, 1, 1, item["starts_at"], item["ends_at"], 1, "")


def test_bad_input_does_not_crash(app, owner):
    for url in ("/api/slots", "/api/slots?doctor_id=1&service_id=1&date=x",
                "/api/calendar?doctor_id=1&service_id=1&month=2026-13",
                "/api/calendar?doctor_id=99999999999&service_id=1&month=2026-12",
                "/api/slots?doctor_id=2&service_id=7&date=2026-12-01"):
        assert owner.get(url).status_code == 400, url
    assert owner.post("/booking", pet_id="x", doctor_id="", service_id="1").status_code == 200
    for day, at in (("2000-01-01", "10:00"), ("x", "y"), ("2099-01-01", "10:00")):
        assert owner.post("/booking", pet_id=1, doctor_id=1, service_id=1, date=day, time=at).status_code == 200


def test_doctor_workflow(app, owner, vet):
    item, _, _ = make_booking(app, owner)
    url = f"/doctor/appointments/{item['id']}"
    vet.post(url + "/status", status="completed")  # рано
    vet.post(url + "/status", status="confirmed")
    assert one(app, "SELECT status FROM appointments WHERE id=%s", (item["id"],))["status"] == "confirmed"
    assert vet.post(url, diagnosis="Заранее").status_code == 403
    with app.app_context():
        past = (clinic_now() - timedelta(days=60)).replace(hour=10, minute=0)
        execute("UPDATE appointments SET starts_at=%s, ends_at=%s WHERE id=%s",
                (past, past + timedelta(minutes=30), item["id"]))
    assert "сначала сохраните диагноз" in body(vet.post(url + "/status", follow=True, status="completed"))
    vet.post(url, diagnosis="Здоров <script>alert(1)</script>", recommendations="Гулять", action="complete")
    page = body(owner.get("/history"))
    assert "Здоров &lt;script&gt;" in page and "<script>alert" not in page and "Гулять" in page


def test_rejected_request_hides_medical_history(app, vet):
    with app.app_context():
        user_id = users.create("n@example.com", "x", "Клиент", "", "client")
        pet_id = pets.create(user_id, {"name": "Н", "species": "Кошка", "breed": "",
                                       "age_years": 1, "sex": "female"})
        start = (clinic_now() + timedelta(days=30)).replace(hour=10, minute=0)
        item = appointments.create(user_id, pet_id, 1, 1, start, start + timedelta(minutes=30), 1, "")
    assert vet.get(f"/doctor/pets/{pet_id}").status_code == 200
    vet.post(f"/doctor/appointments/{item}/status", status="rejected", note="Нет мест")
    assert vet.get(f"/doctor/pets/{pet_id}").status_code == 404
    assert "Медицинская история" not in body(vet.get(f"/doctor/appointments/{item}"))


def test_admin_manages_doctor_schedule_and_services(app, admin):
    data = dict(full_name="Новый Врач", email="vet2@example.com", phone="", specialization="Терапевт",
                experience_years="3", bio="", password="Doctor123", services="1")
    assert admin.post("/admin/doctors/new", **data).status_code == 302
    doctor = one(app, "SELECT d.id, d.user_id FROM doctors d ORDER BY id DESC LIMIT 1")
    new_vet = User(app, "vet2@example.com", "Doctor123")
    assert new_vet.get("/doctor/").status_code == 200
    admin.post(f"/admin/doctors/{doctor['id']}/edit", **dict(data, specialization="Кардиолог", password=""))
    assert one(app, "SELECT specialization FROM doctors WHERE id=%s", (doctor["id"],))["specialization"] == "Кардиолог"

    admin.post("/admin/schedule", doctor=doctor["id"], action="week", work_0="on", start_0="10:00",
               end_0="12:00", break_start_0="", break_end_0="")
    with app.app_context():
        assert list(doctors.schedule(doctor["id"])) == [0]
        today = clinic_now().date()
        slots = booking.free_slots_range(doctor["id"], services.get(1), today + timedelta(days=1),
                                         today + timedelta(days=14))
    monday = min(slots)
    assert monday.weekday() == 0 and [s.hour for s in slots[monday]] == [10, 10, 11, 11]
    admin.post("/admin/schedule", doctor=doctor["id"], action="add_off", day=monday.isoformat(), reason="Отпуск")
    with app.app_context():
        assert monday not in booking.free_slots_range(doctor["id"], services.get(1), monday, monday)
        off_id = doctors.days_off(doctor["id"], monday)[0]["id"]
    admin.post("/admin/schedule", doctor=doctor["id"], action="remove_off", day_off_id=off_id)

    service = dict(name="Рентген", category="Диагностика", description="", price="15000",
                   duration_min="30", icon="pulse", doctors=str(doctor["id"]))
    assert admin.post("/admin/services/new", **service).status_code == 302
    sid = one(app, "SELECT id FROM services WHERE name='Рентген'")["id"]
    admin.post(f"/admin/services/{sid}/edit", **dict(service, price="16000"))
    assert one(app, "SELECT price FROM services WHERE id=%s", (sid,))["price"] == 16000
    assert "уже есть" in body(admin.post("/admin/services/new", **service))
    admin.post(f"/admin/services/{sid}/delete")
    assert one(app, "SELECT 1 AS x FROM services WHERE id=%s", (sid,)) is None
    admin.post("/admin/services/1/delete")  # есть история — только скрывается
    assert one(app, "SELECT is_active FROM services WHERE id=1")["is_active"] is False

    admin.post(f"/admin/doctors/{doctor['id']}/delete")
    assert one(app, "SELECT 1 AS x FROM users WHERE id=%s", (doctor["user_id"],)) is None
    admin.post("/admin/doctors/1/delete")  # есть активные записи
    assert one(app, "SELECT is_active FROM users WHERE id=2")["is_active"] is True


def test_admin_users_appointments_messages(app, admin, owner):
    client_id = one(app, "SELECT id FROM users WHERE email='client@vetclinic.example'")["id"]
    admin.post(f"/admin/users/{client_id}/delete")
    assert one(app, "SELECT 1 AS x FROM users WHERE id=%s", (client_id,))
    admin.post(f"/admin/users/{client_id}/block")
    assert owner.get("/cabinet").status_code == 302  # открытая сессия больше не действует
    admin.post(f"/admin/users/{client_id}/unblock")
    admin.post("/admin/users/1/block")
    assert admin.get("/admin/").status_code == 200

    pending = one(app, "SELECT id FROM appointments WHERE status='pending' LIMIT 1")["id"]
    admin.post(f"/admin/appointments/{pending}/status", status="cancelled")
    assert one(app, "SELECT status FROM appointments WHERE id=%s", (pending,))["status"] == "cancelled"

    User(app).post("/contacts", name="Анна", contact="anna@example.com", body="Здравствуйте, вопрос")
    message = one(app, "SELECT id FROM messages ORDER BY id DESC LIMIT 1")["id"]
    assert "Анна" in body(admin.get("/admin/messages"))
    admin.post(f"/admin/messages/{message}/read")
    admin.post(f"/admin/messages/{message}/delete")


def test_password_change_ends_other_sessions(app, owner):
    second = User(app, "client@vetclinic.example", "Client123!")
    owner.post("/profile", action="password", current_password="Client123!", password="Changed123")
    assert owner.get("/cabinet").status_code == 200
    assert second.get("/cabinet").status_code == 302


def test_slot_calculation():
    day = datetime(2027, 1, 4).date()
    at = lambda h, m=0: datetime(2027, 1, 4, h, m)
    hours = {"start_time": at(9).time(), "end_time": at(12).time(),
             "break_start": at(10).time(), "break_end": at(10, 30).time()}
    slots = booking.compute_slots(day, hours, [{"starts_at": at(11), "ends_at": at(11, 30)}], 60, at(0), 30)
    assert slots == [at(9)]
    assert booking.compute_slots(day, None, [], 30, at(0), 30) == []
