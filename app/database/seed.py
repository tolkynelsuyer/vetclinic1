"""Демонстрационные данные. Даты считаются относительно сегодняшнего дня."""
from datetime import datetime, time, timedelta

from werkzeug.security import generate_password_hash

from ..utils import clinic_now
from . import appointments, doctors, messages, pets, services, users
from .connection import query_one, transaction

PASSWORDS = {"admin": "Admin123!", "doctor": "Doctor123!", "client": "Client123!"}

SERVICES = [
    ("Первичный осмотр", "Терапия", "Осмотр, сбор анамнеза и план дальнейшего лечения.", 7000, 30, "stethoscope"),
    ("Повторный приём", "Терапия", "Контроль состояния и корректировка назначений.", 5000, 30, "clipboard"),
    ("Вакцинация", "Профилактика", "Осмотр перед прививкой, вакцинация и отметка в паспорте.", 9000, 30, "syringe"),
    ("Чипирование", "Профилактика", "Установка микрочипа и оформление данных о нём.", 8000, 30, "chip"),
    ("УЗИ-диагностика", "Диагностика", "Ультразвуковое исследование с заключением врача.", 12000, 30, "pulse"),
    ("Анализ крови", "Диагностика", "Забор крови и разбор результатов.", 10000, 30, "drop"),
    ("Чистка зубов", "Стоматология", "Ультразвуковая чистка и полировка зубов.", 25000, 60, "tooth"),
    ("Стерилизация и кастрация", "Хирургия", "Плановая операция. Перед ней нужна консультация врача.", 35000, 90, "scissors"),
    ("Груминг и гигиена", "Уход", "Стрижка когтей, чистка ушей и гигиенический уход.", 6000, 60, "sparkle"),
]

# имя, email, телефон, специализация, стаж, описание, услуги (номера), рабочие дни
DOCTORS = [
    ("Айгерим Сейткали", "doctor@vetclinic.example", "+7 (700) 000-00-11", "Терапевт", 9,
     "Занимается диагностикой и ведением хронических пациентов. Бережно работает с тревожными животными.",
     [0, 1, 2, 3, 4, 5], (0, 1, 2, 3, 4, 5)),
    ("Данияр Ахметов", "daniyar@vetclinic.example", "+7 (700) 000-00-12", "Хирург", 12,
     "Проводит плановые операции и подробно объясняет владельцам, как ухаживать за питомцем после них.",
     [0, 1, 7, 4], (0, 1, 2, 3, 4)),
    ("Елена Ким", "elena@vetclinic.example", "+7 (700) 000-00-13", "Стоматолог", 7,
     "Лечит заболевания зубов и дёсен у собак и кошек, помогает наладить домашнюю гигиену.",
     [0, 1, 6, 8], (0, 1, 2, 3, 4, 5)),
    ("Тимур Жумабеков", "timur@vetclinic.example", "+7 (700) 000-00-14", "Врач УЗ-диагностики", 6,
     "Специалист по УЗИ и лабораторной диагностике мелких домашних животных.",
     [0, 1, 4, 5, 2], (1, 2, 3, 4, 5)),
]

CLIENTS = [
    ("Мария Иванова", "client@vetclinic.example", "+7 (700) 000-00-21",
     [("Барни", "Собака", "Корги", 3, "male"), ("Муся", "Кошка", "Британская короткошёрстная", 5, "female")]),
    ("Арман Нурланов", "arman@vetclinic.example", "+7 (700) 000-00-22",
     [("Рекс", "Собака", "Немецкая овчарка", 6, "male"), ("Кеша", "Птица", "Волнистый попугай", 2, "male")]),
    ("Ольга Петрова", "olga@vetclinic.example", "+7 (700) 000-00-23",
     [("Снежок", "Кролик", "Карликовый", 1.5, "male")]),
]


def _working_day(base, offset, weekdays):
    """offset-й рабочий день врача после base (отрицательный — до base)."""
    step, left, day = (1 if offset >= 0 else -1), abs(offset), base
    while left or day.weekday() not in weekdays:
        day += timedelta(days=step)
        if day.weekday() in weekdays and left:
            left -= 1
    return day


def seed_demo():
    if query_one("SELECT 1 AS x FROM users LIMIT 1"):
        return False
    hashes = {role: generate_password_hash(p) for role, p in PASSWORDS.items()}
    today = clinic_now().date()

    with transaction():
        users.create("admin@vetclinic.example", hashes["admin"], "Администратор клиники",
                     "+7 (700) 000-00-01", "admin")

        service_ids = [services.create(dict(zip(services.FIELDS, row))) for row in SERVICES]

        doctor_ids = []
        for name, email, phone, spec, years, bio, offered, weekdays in DOCTORS:
            user_id = users.create(email, hashes["doctor"], name, phone, "doctor")
            doctor_id = doctors.create(user_id, spec, years, bio)
            doctors.set_services(doctor_id, [service_ids[i] for i in offered])
            doctors.save_schedule(doctor_id, [
                {"weekday": w,
                 "start": time(10) if w == 5 else time(9),
                 "end": time(16) if w == 5 else time(18),
                 "break_start": None if w == 5 else time(13),
                 "break_end": None if w == 5 else time(14)} for w in weekdays])
            doctor_ids.append(doctor_id)

        client_ids, pet_ids = [], []
        for name, email, phone, animals in CLIENTS:
            client_id = users.create(email, hashes["client"], name, phone, "client")
            client_ids.append(client_id)
            for pet in animals:
                data = dict(zip(("name", "species", "breed", "age_years", "sex"), pet))
                pet_ids.append((client_id, pets.create(client_id, data)))

        # питомец, врач, услуга, рабочий день, время, статус, комментарий клиента, заключение
        visits = [
            (0, 0, 2, -20, time(10), "completed", "Плановая прививка.",
             ("Клинически здоров. Проведена плановая вакцинация.",
              "Вес в норме, реакции на осмотр спокойные.",
              "24 часа без активных прогулок. Следующую прививку сделать через год.")),
            (1, 2, 6, -12, time(11), "completed", "Неприятный запах из пасти.",
             ("Зубной камень, лёгкий гингивит.", "Выполнена ультразвуковая чистка.",
              "Мягкий корм 3 дня, чистить зубы 2–3 раза в неделю. Контроль через 6 месяцев.")),
            (2, 0, 0, -6, time(15), "completed", "Прихрамывает на переднюю лапу.",
             ("Растяжение связок правой передней конечности.", "Перелом при осмотре не заподозрен.",
              "Покой 10 дней, короткие прогулки на поводке. При ухудшении — повторный приём.")),
            (0, 3, 4, -3, time(12), "completed", "Профилактическое обследование.",
             ("Отклонений по результатам УЗИ не выявлено.", "", "Профилактический осмотр раз в год.")),
            (4, 0, 1, -2, time(16), "no_show", "", None),
            (0, 0, 0, 1, time(10), "confirmed", "Стал меньше есть последние два дня.", None),
            (1, 2, 1, 2, time(11, 30), "pending", "Контроль после чистки зубов.", None),
            (2, 0, 1, 2, time(15), "pending", "Проверить лапу.", None),
            (3, 0, 0, 3, time(11), "confirmed", "Попугай стал вялым.", None),
            (4, 1, 0, 4, time(14, 30), "pending", "Консультация перед операцией.", None),
            (3, 3, 5, 5, time(10, 30), "cancelled", "", None),
        ]
        for pet_i, doc_i, srv_i, offset, at, status, comment, record in visits:
            weekdays = [w for w in DOCTORS[doc_i][7] if w != 5]
            day = _working_day(today, offset, weekdays)
            starts = datetime.combine(day, at)
            _, _, _, price, duration, _ = SERVICES[srv_i]
            client_id, pet_id = pet_ids[pet_i]
            appointment_id = appointments.create(
                client_id, pet_id, doctor_ids[doc_i], service_ids[srv_i],
                starts, starts + timedelta(minutes=duration), price, comment)
            if status != "pending":
                appointments.change_status(appointment_id, "pending", status)
            if record:
                appointments.save_record(appointment_id, *record)

        messages.create("Гость сайта", "guest@example.com",
                        "Здравствуйте! Можно ли привести на приём хорька?")
    return True
