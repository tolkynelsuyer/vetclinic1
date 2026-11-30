from .connection import execute, query, query_one

SELECT = """
SELECT a.*, p.name AS pet_name, p.species, p.breed, p.age_years, p.sex,
       s.name AS service_name, s.duration_min,
       du.full_name AS doctor_name, d.specialization,
       c.full_name AS client_name, c.phone AS client_phone, c.email AS client_email,
       v.diagnosis, v.comments, v.recommendations
FROM appointments a
JOIN pets p ON p.id = a.pet_id
JOIN services s ON s.id = a.service_id
JOIN doctors d ON d.id = a.doctor_id
JOIN users du ON du.id = d.user_id
JOIN users c ON c.id = a.client_id
LEFT JOIN visit_records v ON v.appointment_id = a.id
"""

ACTIVE = ("pending", "confirmed")


def get(appointment_id):
    return query_one(SELECT + " WHERE a.id = %s", (appointment_id,))


def find(client_id=None, doctor_id=None, pet_id=None, status=None, statuses=None,
         date_from=None, date_to=None, text=None, newest_first=False, limit=None):
    sql, params = SELECT + " WHERE TRUE", []
    for column, value in (("a.client_id", client_id), ("a.doctor_id", doctor_id),
                          ("a.pet_id", pet_id), ("a.status", status)):
        if value:
            sql += f" AND {column} = %s"
            params.append(value)
    if statuses:
        sql += " AND a.status IN (" + ", ".join(["%s"] * len(statuses)) + ")"
        params += list(statuses)
    if date_from:
        sql += " AND a.starts_at >= %s"
        params.append(date_from)
    if date_to:
        sql += " AND a.starts_at < %s"
        params.append(date_to)
    if text:
        sql += " AND (c.full_name ILIKE %s OR p.name ILIKE %s)"
        params += [f"%{text}%"] * 2
    sql += " ORDER BY a.starts_at " + ("DESC" if newest_first else "ASC")
    if limit:
        sql += " LIMIT %s"
        params.append(limit)
    return query(sql, params)


def busy_intervals(doctor_id, start, end):
    return query("SELECT starts_at, ends_at FROM appointments WHERE doctor_id = %s "
                 "AND status IN ('pending','confirmed','completed') "
                 "AND starts_at < %s AND ends_at > %s", (doctor_id, end, start))


def create(client_id, pet_id, doctor_id, service_id, starts_at, ends_at, price, comment):
    return query_one(
        "INSERT INTO appointments (client_id, pet_id, doctor_id, service_id, starts_at, ends_at, "
        "price, client_comment) VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
        (client_id, pet_id, doctor_id, service_id, starts_at, ends_at, price, comment))["id"]


def change_status(appointment_id, old_status, new_status, note=""):
    """Меняет статус, только если он не изменился с момента чтения."""
    return execute("UPDATE appointments SET status = %s, status_note = %s "
                   "WHERE id = %s AND status = %s", (new_status, note, appointment_id, old_status))


def save_record(appointment_id, diagnosis, comments, recommendations):
    execute("INSERT INTO visit_records (appointment_id, diagnosis, comments, recommendations) "
            "VALUES (%s, %s, %s, %s) ON CONFLICT (appointment_id) DO UPDATE SET "
            "diagnosis = EXCLUDED.diagnosis, comments = EXCLUDED.comments, "
            "recommendations = EXCLUDED.recommendations, updated_at = now()",
            (appointment_id, diagnosis, comments, recommendations))


def future_active(doctor_id, now):
    return find(doctor_id=doctor_id, statuses=ACTIVE, date_from=now)
