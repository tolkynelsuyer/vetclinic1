from .connection import execute, query, query_one

SELECT = ("SELECT d.*, u.full_name, u.email, u.phone, u.is_active "
          "FROM doctors d JOIN users u ON u.id = d.user_id")


def all_doctors(active_only=True, service_id=None):
    sql, params = SELECT + " WHERE TRUE", []
    if active_only:
        sql += " AND u.is_active"
    if service_id:
        sql += (" AND EXISTS (SELECT 1 FROM doctor_services ds "
                "WHERE ds.doctor_id = d.id AND ds.service_id = %s)")
        params.append(service_id)
    return query(sql + " ORDER BY d.id", params)


def get(doctor_id):
    return query_one(SELECT + " WHERE d.id = %s", (doctor_id,))


def get_by_user(user_id):
    return query_one(SELECT + " WHERE d.user_id = %s", (user_id,))


def create(user_id, specialization, experience_years, bio):
    return query_one(
        "INSERT INTO doctors (user_id, specialization, experience_years, bio) "
        "VALUES (%s, %s, %s, %s) RETURNING id",
        (user_id, specialization, experience_years, bio))["id"]


def update(doctor_id, specialization, experience_years, bio):
    execute("UPDATE doctors SET specialization = %s, experience_years = %s, bio = %s WHERE id = %s",
            (specialization, experience_years, bio, doctor_id))


def service_ids(doctor_id):
    return {r["service_id"] for r in query(
        "SELECT service_id FROM doctor_services WHERE doctor_id = %s", (doctor_id,))}


def set_services(doctor_id, ids):
    execute("DELETE FROM doctor_services WHERE doctor_id = %s", (doctor_id,))
    for service_id in ids:
        execute("INSERT INTO doctor_services (doctor_id, service_id) "
                "SELECT %s, id FROM services WHERE id = %s", (doctor_id, service_id))


def schedule(doctor_id):
    rows = query("SELECT * FROM schedules WHERE doctor_id = %s ORDER BY weekday", (doctor_id,))
    return {r["weekday"]: r for r in rows}


def save_schedule(doctor_id, days):
    execute("DELETE FROM schedules WHERE doctor_id = %s", (doctor_id,))
    for d in days:
        execute("INSERT INTO schedules (doctor_id, weekday, start_time, end_time, break_start, break_end) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (doctor_id, d["weekday"], d["start"], d["end"], d["break_start"], d["break_end"]))


def days_off(doctor_id, from_day):
    return query("SELECT * FROM days_off WHERE doctor_id = %s AND day >= %s ORDER BY day",
                 (doctor_id, from_day))


def add_day_off(doctor_id, day, reason):
    execute("INSERT INTO days_off (doctor_id, day, reason) VALUES (%s, %s, %s) "
            "ON CONFLICT (doctor_id, day) DO UPDATE SET reason = EXCLUDED.reason",
            (doctor_id, day, reason))


def remove_day_off(day_off_id, doctor_id):
    execute("DELETE FROM days_off WHERE id = %s AND doctor_id = %s", (day_off_id, doctor_id))
